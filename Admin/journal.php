<?php
session_start();
if (!isset($_SESSION['admin'], $_SESSION['employee_id'])) {
    header('Location: login.php');
    exit;
}
$_SESSION['parcel_token'] ??= bin2hex(random_bytes(32));
header("Content-Security-Policy: default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'");
header('Cache-Control: no-store');
header('Referrer-Policy: no-referrer');
?>
<!doctype html>
<html lang="th" data-mode="branch">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="parcel-token" content="<?= htmlspecialchars($_SESSION['parcel_token'], ENT_QUOTES, 'UTF-8') ?>">
<title>สมุดรายวันสาขา · Chaylueklab Express</title>
<link rel="stylesheet" href="../parcel/public/style.css">
<link rel="stylesheet" href="../parcel/public/journal.css">
<script type="module" src="../parcel/public/journal.js"></script>
<link rel="stylesheet" href="../parcel/public/print.css">
</head>
<body><div id="journal"></div></body>
</html>
