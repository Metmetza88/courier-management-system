<?php
session_start();
if (!isset($_SESSION['admin'], $_SESSION['employee_id'])) {
    header('Location: login.php');
    exit;
}
$_SESSION['parcel_token'] ??= bin2hex(random_bytes(32));
header("Content-Security-Policy: default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'");
header('Cache-Control: no-store');
?>
<!doctype html>
<html lang="th">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <meta name="parcel-token" content="<?= $_SESSION['parcel_token'] ?>">
    <title>CHAYLUEKLAB · Smart Parcel Pro</title>
    <link rel="stylesheet" href="assets/css/parcel.css">
    <script defer src="assets/js/parcel.js"></script>
</head>
<body>
<header><div><a href="index.php">← กลับหน้าหลัก</a><b>CHAYLUEKLAB</b></div></header>
<main>
    <div class="title"><h1>Smart Parcel Pro</h1><strong>Sandbox · B-3703</strong></div>
    <p><a href="journal.php">สมุดรายวันสาขา · บิลและพัสดุ</a> · บันทึกยอดจากช่องทางอื่นเท่านั้น</p>
    <p><a href="../parcel/public/index.html#bills" target="_blank" rel="noopener noreferrer">ทดลองจ่ายบิลและเติมเงิน ↗</a> · เปิดเดโมแยก ไม่ตัดเงินจริง ไม่รวมในยอดสาขา</p>
    <p id="availability"></p>
    <button id="verify" type="button" disabled>ตรวจสอบบัญชี Sandbox</button>
    <p role="status" hidden id="message"></p>
    <section>
        <h2>รายได้และกำไรแยกสาขา</h2>
        <p>ยอดสะสมจากรายการ Sandbox ที่ยืนยันแล้วเท่านั้น · บาท</p>
        <div class="scroll"><table>
            <thead><tr><th>สาขา</th><th>กล่อง</th><th>ต้นทุน</th><th>ค่าบริการ</th><th>รายได้สุทธิ</th><th>กำไร</th></tr></thead>
            <tbody id="summary"></tbody>
        </table></div>
    </section>
    <section>
        <h2>เช็กค่าส่งในประเทศ</h2>
        <p>ระบบใช้ชื่อ ที่อยู่ และเบอร์โทรสมมติ · ส่งครั้งละ 1 กล่อง ไม่เก็บเงินปลายทาง</p>
        <button id="sample" type="button" class="secondary">ใช้ตัวอย่าง 10400 → 10500 · 1 กก.</button>
        <form id="quote">
            <label>สาขาที่รับฝาก<select required id="branch"></select></label>
            <div class="pair">
            <?php foreach (['from'=>'ผู้ส่ง', 'to'=>'ผู้รับ'] as $side=>$name): ?>
                <fieldset><legend><?= $name ?></legend>
                    <div class="grid">
                    <?php foreach (['district'=>'ตำบล / แขวง', 'state'=>'อำเภอ / เขต', 'province'=>'จังหวัด', 'postcode'=>'รหัสไปรษณีย์'] as $field=>$label): ?>
                        <label><?= $label ?><input required autocomplete="off" maxlength="200" name="<?= $side.'.'.$field ?>"
                        <?php if ($field==='postcode'): ?>inputmode="numeric" pattern="[0-9]{5}"<?php endif ?>></label>
                    <?php endforeach ?>
                    </div>
                </fieldset>
            <?php endforeach ?>
            </div>
            <div class="grid">
                <?php foreach (['weight'=>'น้ำหนัก (กรัม)', 'width'=>'กว้าง (ซม.)', 'length'=>'ยาว (ซม.)', 'height'=>'สูง (ซม.)'] as $field=>$label): ?>
                    <label><?= $label ?><input required name="parcel.<?= $field ?>" type="number" inputmode="numeric" min="1" max="<?= $field === 'weight' ? 100000 : 300 ?>"></label>
                <?php endforeach ?>
            </div>
            <button disabled id="check">ตรวจราคา SHIPPOP</button>
        </form>
        <form id="booking" hidden>
            <div id="services"></div>
            <fieldset id="charges">
                <legend>ยอดเรียกเก็บ (บาท)</legend>
                <div class="grid">
                <?php foreach (['sale'=>'ราคาขายค่าส่ง', 'service_fee'=>'ค่าบริการเพิ่ม', 'discount'=>'ส่วนลด'] as $field=>$label): ?>
                    <label><?= $label ?><input name="<?= $field ?>" type="number" step="0.01" min="0" max="9999999.99" required value="0"></label>
                <?php endforeach ?>
                </div>
                <p id="total"></p>
                <button id="book">จองใน Sandbox</button>
            </fieldset>
        </form>
    </section>
    <section>
        <div class="title"><h2>รายการพัสดุ</h2><button id="refresh">โหลดใหม่</button></div>
        <p>100 รายการล่าสุด · ตรวจต้นทุนอีกครั้งก่อนยืนยัน</p>
        <div id="history"></div>
    </section>
</main>
</body>
</html>
