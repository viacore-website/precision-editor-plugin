<?php
// Live preview of the website for the precision-editor plugin, run by PHP's built-in server:
//   php -S 127.0.0.1:8770 -t <website folder> <plugin>/preview/router.php
//
// - Serves the website folder as the live site would (the .htaccess blog addresses included),
//   so every edit shows on the next load.
// - Adds the editor bar (toolbar.js) to every page.
// - Relays the bar's buttons to Claude through a folder inside the website's git directory
//   (<git dir>/precision-preview/), which the plugin's hooks module watches. Only pages this
//   server made know the session secret, so another web page cannot drive Claude through it.

$root = rtrim(str_replace('\\', '/', $_SERVER['DOCUMENT_ROOT']), '/');
$path = urldecode(parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH) ?: '/');
// One spelling for every check below: backslashes are path separators on Windows, and Mac and
// Windows disks ignore letter case, so /.GIT, /%5C.git and /GITKEY must be caught like /.git.
$path = preg_replace('#/+#', '/', str_replace('\\', '/', $path));
$lower = strtolower($path);
ini_set('display_errors', '0');      // never show PHP warnings (with server paths) to the browser

/** <git dir>/precision-preview, also for a worktree (where .git is a file naming the git dir). */
function channel_dir($root) {
    $git = "$root/.git";
    if (is_file($git) && preg_match('/^gitdir:\s*(.+)$/m', file_get_contents($git), $m)) {
        $git = trim($m[1]);
        if (!preg_match('#^([A-Za-z]:)?[/\\\\]#', $git)) $git = "$root/$git";
    }
    return rtrim(str_replace('\\', '/', $git), '/') . '/precision-preview';
}
$channel = channel_dir($root);
$secret = is_file("$channel/secret") ? trim(file_get_contents("$channel/secret")) : '';

function send_json($data, $status = 200) {
    http_response_code($status);
    header('Content-Type: application/json');
    header('Cache-Control: no-store');
    echo json_encode($data);
    return true;
}

// ---- the editor bar's own addresses -------------------------------------------------------
if (strpos($path, '/__editor/') === 0) {
    $name = substr($path, strlen('/__editor/'));
    if ($name === 'toolbar.js') {
        header('Content-Type: application/javascript');
        header('Cache-Control: no-store');
        readfile(__DIR__ . '/toolbar.js');
        return true;
    }
    $given = $_SERVER['HTTP_X_EDITOR_SECRET'] ?? '';
    if ($secret === '' || !hash_equals($secret, $given)) {
        return send_json(['error' => 'not connected'], 403);
    }
    if ($name === 'state') {
        $state = is_file("$channel/state.json") ? json_decode(file_get_contents("$channel/state.json"), true) : null;
        if (!is_array($state) || !isset($state['token']) || !is_string($state['token'])) {
            return send_json(['connected' => false]);
        }
        return send_json([
            'connected' => true,
            'token' => $state['token'],
            'busy' => !empty($state['busy']),
            'change' => is_string($state['change'] ?? null) ? $state['change'] : '',
            'approver' => is_string($state['approver'] ?? null) ? $state['approver'] : 'Kyle',
            'step' => is_string($state['step'] ?? null) ? mb_substr($state['step'], 0, 80) : '',
        ]);
    }
    if ($name === 'request' && $_SERVER['REQUEST_METHOD'] === 'POST') {
        $in = json_decode(file_get_contents('php://input'), true);
        $kinds = ['select', 'send', 'undo', 'preview'];
        if (!is_array($in) || !in_array($in['kind'] ?? '', $kinds, true)) {
            return send_json(['error' => 'unknown request'], 400);
        }
        $clip = function ($s, $n) { return mb_substr(trim(preg_replace('/\s+/u', ' ', (string)$s)), 0, $n); };
        $request = [
            'id' => sprintf('%.6f', microtime(true)),
            'kind' => $in['kind'],
            'page' => $clip($in['page'] ?? '', 200),
            'element' => $clip($in['element'] ?? '', 40),
            'text' => $clip($in['text'] ?? '', 120),
            'image' => $clip($in['image'] ?? '', 200),
            'where' => $clip($in['where'] ?? '', 300),
            'shared' => !empty($in['shared']),
        ];
        @mkdir($channel, 0777, true);
        file_put_contents("$channel/request.json", json_encode($request));
        return send_json(['ok' => true, 'id' => $request['id']]);
    }
    if ($name === 'form' && $_SERVER['REQUEST_METHOD'] === 'POST') {
        // A contact form "sent" in the preview: record which fields came through filled (values not kept).
        $in = json_decode(file_get_contents('php://input'), true);
        if (!is_array($in)) return send_json(['error' => 'bad'], 400);
        $data = json_decode((string)($in['body'] ?? ''), true);
        $filled = []; $empty = [];
        if (is_array($data)) {
            foreach ($data as $k => $v) {
                if (is_array($v) || is_object($v)) continue;
                if (trim((string)$v) === '') $empty[] = (string)$k; else $filled[] = (string)$k;
            }
        }
        $file = "$channel/forms.json";
        $all = is_file($file) ? (json_decode(file_get_contents($file), true) ?: []) : [];
        $all[] = ['time' => time(), 'page' => mb_substr((string)($in['page'] ?? ''), 0, 200),
                  'formId' => is_array($data) && is_string($data['formId'] ?? null) ? mb_substr($data['formId'], 0, 80) : '',
                  'filled' => array_slice($filled, 0, 60), 'empty' => array_slice($empty, 0, 60)];
        @mkdir($channel, 0777, true);
        file_put_contents($file, json_encode(array_slice($all, -30)));
        return send_json(['ok' => true]);
    }
    if ($name === 'errors' && $_SERVER['REQUEST_METHOD'] === 'POST') {
        $in = json_decode(file_get_contents('php://input'), true);
        if (!is_array($in) || !is_array($in['errors'] ?? null)) return send_json(['error' => 'bad'], 400);
        $file = "$channel/errors.json";
        $all = is_file($file) ? (json_decode(file_get_contents($file), true) ?: []) : [];
        foreach (array_slice($in['errors'], 0, 10) as $msg) {
            $all[] = ['time' => time(), 'page' => mb_substr((string)($in['page'] ?? ''), 0, 200),
                      'message' => mb_substr((string)$msg, 0, 300)];
        }
        @mkdir($channel, 0777, true);
        file_put_contents($file, json_encode(array_slice($all, -60)));
        return send_json(['ok' => true]);
    }
    return send_json(['error' => 'not found'], 404);
}

// ---- never serve the repo's plumbing ------------------------------------------------------
foreach (explode('/', $lower) as $part) {
    if ($part !== '' && ($part[0] === '.' || $part === '..')) { http_response_code(404); echo 'Not found'; return true; }
}
if (preg_match('#^/(gitkey(\.pub)?$|dev-files(/|$)|node_modules(/|$)|_audit(/|$)|outdated(/|$))#', $lower)) {
    http_response_code(404); echo 'Not found'; return true;
}

// ---- the editor bar is added to every page -------------------------------------------------
// Pages load their fonts from the live domain, which browsers refuse for another address
// (localhost): in the preview they come from the website folder's own fonts/ instead.
function local_fonts($text) {
    return str_replace(['https://precisionlandscaping.ca/fonts/', 'https://www.precisionlandscaping.ca/fonts/'], '/fonts/', $text);
}

/** Only for HTML: JSON and other data a PHP file answers must reach the page untouched. */
function is_html_response($out) {
    foreach (headers_list() as $h) {
        if (stripos($h, 'Content-Type:') === 0 && stripos($h, 'text/html') === false) return false;
    }
    return stripos($out, '</body>') !== false || stripos($out, '<html') !== false;
}

/** A plain page (with the editor bar) for when there is nothing to show at an address. */
function friendly_page($title, $message, $status = 404) {
    http_response_code($status);
    header('Content-Type: text/html; charset=UTF-8');
    header('Cache-Control: no-store');
    return '<!doctype html><html><head><meta charset="utf-8"><title>' . htmlspecialchars($title) . '</title>'
        . '<meta name="viewport" content="width=device-width,initial-scale=1"></head>'
        . '<body style="font:17px/1.5 -apple-system,BlinkMacSystemFont,Segoe UI,sans-serif;max-width:560px;margin:12vh auto;padding:0 20px;color:#222">'
        . '<h1 style="font-size:24px">' . htmlspecialchars($title) . '</h1><p>' . $message . '</p>'
        . '<p><a href="/">Go to the home page</a></p></body></html>';
}

// First thing in <head>: catch script errors (site check lists them) and make contact forms only
// pretend to send - in the preview nothing may reach the office's enquiry system.
const EARLY = '<script>(function(){var w=window;w.__peErrors=w.__peErrors||[];w.addEventListener(\'error\',function(e){w.__peErrors.push(String(e.message||\'error\')+(e.filename?\' (\'+e.filename.split(\'/\').pop()+\':\'+e.lineno+\')\':\'\'))});w.addEventListener(\'unhandledrejection\',function(e){w.__peErrors.push(\'Unhandled: \'+String(e.reason&&e.reason.message||e.reason))});var f=w.fetch;if(f&&!w.__peStub){w.__peStub=1;w.fetch=function(i,o){var u=typeof i===\'string\'?i:(i&&i.url)||\'\';if(/lead-intercep|\/api\/leads\//i.test(u)){w.__peFormSent=(w.__peFormSent||0)+1;w.__peFormBody=o&&o.body;try{var c=w.__PRECISION_EDITOR__||{};f(\'/__editor/form\',{method:\'POST\',keepalive:true,headers:{\'X-Editor-Secret\':c.secret||\'\',\'Content-Type\':\'application/json\'},body:JSON.stringify({page:location.pathname,body:typeof (o&&o.body)===\'string\'?o.body.slice(0,20000):\'\'})})}catch(x){}return Promise.resolve(new Response(JSON.stringify({success:true,preview:true,id:\'preview\',leadId:\'preview-lead\'}),{status:200,headers:{\'Content-Type\':\'application/json\'}}))}return f.apply(this,arguments)}}})();</script>';

function with_bar($html, $secret) {
    if (!is_html_response($html)) return $html;
    $html = local_fonts($html);
    $head = stripos($html, '<head');
    if ($head !== false && ($close = strpos($html, '>', $head)) !== false) {
        $html = substr($html, 0, $close + 1) . EARLY . substr($html, $close + 1);
    } else {
        $html = EARLY . $html;
    }
    $tag = '<script>window.__PRECISION_EDITOR__=' . json_encode(['secret' => $secret]) . ';</script>'
         . '<script src="/__editor/toolbar.js" defer></script>';
    $at = strripos($html, '</body>');
    return $at === false ? $html . $tag : substr($html, 0, $at) . $tag . substr($html, $at);
}

// A PHP page that stops on a mistake (usually a typing slip in the blog file) explains itself.
register_shutdown_function(function () {
    $e = error_get_last();
    if ($e && in_array($e['type'], [E_ERROR, E_PARSE, E_COMPILE_ERROR, E_CORE_ERROR], true)) {
        echo friendly_page('This page has a typing mistake',
            'Something in the text stops it from showing (often a missing quote mark in a blog post). '
            . 'Tell Claude: <b>"the page is blank"</b>, and it will find and fix it.', 500);
    }
});

// A folder address without its slash (/pools): go to the folder's page, as the live site does.
if ($path !== '/' && substr($path, -1) !== '/' && is_dir($root . $path) && is_file($root . $path . '/index.html')) {
    header('Location: ' . $path . '/');
    http_response_code(301);
    return true;
}

// The site's .htaccess blog addresses: /blog/<slug> and /pools/blog/<slug>
if (preg_match('#^/(pools/)?blog/([A-Za-z0-9!_-]+)/?$#', $path, $m)) {
    $_GET['title'] = $m[2];
    $dir = $root . '/' . rtrim($m[1], '/');
    chdir($dir);
    ob_start(function ($out) use ($secret) { return with_bar($out, $secret); });
    require "$dir/blog-article.php";
    return true;
}

if (substr($path, -4) === '.css' && is_file($root . $path)) {
    header('Content-Type: text/css');
    header('Cache-Control: no-store');
    echo local_fonts(file_get_contents($root . $path));
    return true;
}

$file = $root . ($path === '/' || substr($path, -1) === '/' ? rtrim($path, '/') . '/index.html' : $path);
if (substr($file, -5) === '.html' && is_file($file)) {
    header('Content-Type: text/html; charset=UTF-8');
    header('Cache-Control: no-store');
    echo with_bar(file_get_contents($file), $secret);
    return true;
}
if (substr($file, -4) === '.php' && is_file($file)) {
    chdir(dirname($file));
    ob_start(function ($out) use ($secret) { return with_bar($out, $secret); });
    require $file;
    return true;
}
if (!is_file($file) && (substr($file, -5) === '.html' || substr($file, -4) === '.php' || strpos(basename($path), '.') === false)) {
    echo with_bar(friendly_page("This page isn't in your copy",
        'There is no page at this address in the copy you are working on. It may be in another of your changes, '
        . 'or not made yet. Ask Claude: <b>"where is this page?"</b>'), $secret);
    return true;
}
return false;   // photos, styles, scripts: served as they are
