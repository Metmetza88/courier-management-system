<?php

function deleteDataTables($data){
    include 'connection.php';

    $id_fild =  $data['id_fild'];
    $id =  $data['id'];
    $table = $data['table'];

    $allowed = ['area'=>'area_id','branch'=>'branch_id','customer'=>'customer_id',
                'employee'=>'emp_id','price_table'=>'price_id','request'=>'request_id'];
    if (!isset($allowed[$table]) || $allowed[$table] !== $id_fild) return false;
    if (!isset($_SESSION['admin']) && ($table !== 'customer' ||
        (string)($_SESSION['customer'] ?? '') !== (string)$id)) return false;
    if (in_array($table, ['branch','employee','area'], true) && ($_SESSION['admin'] ?? '') !== 'admin') return false;
    $stmt = $con->prepare("UPDATE `$table` SET is_deleted=1 WHERE `$id_fild`=?");
    $stmt->bind_param('s', $id);
    return $stmt->execute();
}

function permanantDeleteDataTable($data){
    include 'connection.php';
    $table = $data['table'];
    $id_fild = $data['id_fild'];
    $allowed = ['gallery'=>'gallery_id','contact'=>'contact_id'];
    if (!isset($_SESSION['admin'], $allowed[$table]) || $allowed[$table] !== $id_fild) return false;
    $stmt = $con->prepare("DELETE FROM `$table` WHERE `$id_fild`=?");
    $stmt->bind_param('s', $data['id']);
    return $stmt->execute();
}

function deleteAllCartItems($customer_id){

	include 'connection.php';

	$sql2 = "DELETE FROM cart where customer_id = $customer_id";
    return mysqli_query($con, $sql2);
}


?>