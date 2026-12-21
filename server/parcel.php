<?php
// The backend socket is private. Only the PHP session supplies an employee identity.
session_start();
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');
header('Content-Type: application/json; charset=utf-8');

function parcelError($code, $error) {
    http_response_code($code);
    echo json_encode(['ok'=>false, 'error'=>$error]);
    exit;
}

if ($_SERVER['REQUEST_METHOD'] !== 'POST') parcelError(405, 'invalid_input');
if (!isset($_SESSION['employee_id'], $_SESSION['admin'], $_SESSION['parcel_token']) ||
    !hash_equals($_SESSION['parcel_token'], $_SERVER['HTTP_X_PARCEL_TOKEN'] ?? '')) {
    parcelError(403, 'forbidden');
}
$body = json_decode(file_get_contents('php://input', false, null, 0, 24577), true, 12);
if (!is_array($body)) parcelError(400, 'invalid_input');
$request = json_encode(['employee_id'=>$_SESSION['employee_id'], 'email'=>$_SESSION['admin'], 'body'=>$body]);
session_write_close();
if (!$request || strlen($request) >= 32768) parcelError(400, 'invalid_input');

$path = getenv('PARCEL_SOCKET') ?: '/run/smart-parcel/backend.sock';
$socket = @stream_socket_client('unix://' . $path, $errno, $errstr, 3);
if (!$socket) parcelError(503, 'backend_offline');
stream_set_timeout($socket, 115);
if (fwrite($socket, $request . "\n") !== strlen($request)+1) parcelError(502, 'transport');
$response = json_decode(fgets($socket, 14*1024*1024), true);
fclose($socket);
if (!is_array($response)) parcelError(502, 'transport');
if (empty($response['ok'])) {
    $error = $response['error'] ?? 'internal';
    parcelError($error === 'forbidden' ? 403 : 422, $error);
}
if (($body['action'] ?? '') === 'label') {
    $pdf = base64_decode($response['data']['pdf'], true);
    if (strncmp($pdf, '%PDF-', 5) !== 0) parcelError(502, 'invalid_response');
    header('Content-Type: application/pdf');
    header('Content-Disposition: attachment; filename="shippop-4x6.pdf"');
    echo $pdf;
    exit;
}
echo json_encode($response);
