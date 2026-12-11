CREATE OR REPLACE PROCEDURE order_reconcile (
    p_batch_id IN NUMBER,
    p_updated  OUT NUMBER
) AS
    -- Match open orders with captured payments in the nightly batch.
    CURSOR c_orders IS
        SELECT o.order_id, o.order_total, o.currency_code
          FROM billing.orders o
         WHERE o.batch_id = p_batch_id
           AND o.status = 'OPEN'
           FOR UPDATE OF o.status SKIP LOCKED;
    v_paid NUMBER(14, 2);
    v_state VARCHAR2(20);
BEGIN
    p_updated := 0;
    FOR rec IN c_orders LOOP
        SAVEPOINT current_order;
        BEGIN
            SELECT NVL(SUM(amount), 0)
              INTO v_paid
              FROM billing.payments
             WHERE order_id = rec.order_id
               AND currency_code = rec.currency_code
               AND payment_state = 'CAPTURED';

            IF ABS(v_paid - rec.order_total) < 0.01 THEN
                v_state := 'SETTLED';
            ELSIF v_paid > rec.order_total THEN
                v_state := 'OVERPAID';
            ELSE
                v_state := 'REVIEW';
            END IF;

            UPDATE billing.orders
               SET status = v_state, reconciled_at = SYSDATE
             WHERE CURRENT OF c_orders;
            INSERT INTO billing.reconcile_log
                (order_id, batch_id, paid_amount, result_code)
            VALUES (rec.order_id, p_batch_id, v_paid, v_state);
            p_updated := p_updated + 1;
        EXCEPTION
            WHEN VALUE_ERROR THEN
                ROLLBACK TO current_order;
                INSERT INTO billing.reconcile_errors (order_id, reason)
                VALUES (rec.order_id, 'INVALID AMOUNT');
        END;
    END LOOP;
    -- The caller owns the transaction boundary.
EXCEPTION
    WHEN OTHERS THEN
        RAISE;
END order_reconcile;
/
