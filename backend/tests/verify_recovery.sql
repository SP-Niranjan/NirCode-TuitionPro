DO $checks$
DECLARE
    centre_uuid uuid;
BEGIN
    SELECT id INTO STRICT centre_uuid FROM workspace_centre WHERE slug = 'synthetic-recovery';
    IF (SELECT count(*) FROM workspace_centre WHERE slug LIKE 'synthetic-recovery%') <> 2
       OR (SELECT count(*) FROM workspace_membership WHERE centre_id = centre_uuid AND role = 'administrator') <> 1
       OR (SELECT count(*) FROM billing_feerule WHERE centre_id = centre_uuid) <> 4
       OR (SELECT count(*) FROM notifications_template WHERE centre_id = centre_uuid) <> 6
       OR NOT EXISTS (
           SELECT 1 FROM students_student s JOIN students_guardian g ON g.student_id = s.id
           JOIN billing_monthlybill b ON b.student_id = s.id
           JOIN billing_paymentallocation a ON a.bill_id = b.id
           JOIN billing_payment p ON p.id = a.payment_id AND p.student_id = s.id AND p.centre_id = s.centre_id
           JOIN attendance_record r ON r.student_id = s.id
           JOIN attendance_session t ON t.id = r.session_id AND t.batch_id = s.batch_id
           JOIN notifications_notice n ON n.student_id = s.id AND n.centre_id = s.centre_id
               AND n.guardian_id_snapshot = g.id AND n.source = r.id::text
           WHERE s.centre_id = centre_uuid AND p.amount = 210.25 AND a.amount = p.amount
                 AND b.base_total - a.amount = 289.75 AND r.status = 'absent' AND n.status = 'prepared'
       ) THEN
        RAISE EXCEPTION 'Synthetic recovery verification failed';
    END IF;
END
$checks$;
