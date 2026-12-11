CREATE OR REPLACE PACKAGE BODY PKG_LOYALTY_MAINT AS

    -- Legacy Nightly Job: Expires stale reward points and downgrades inactive tiers
    -- Warning: Directly mutates CUSTOMER_WALLET and writes to LEGACY_AUDIT_LOG
    PROCEDURE PRC_EXPIRE_STALE_POINTS(
        p_cutoff_days IN NUMBER DEFAULT 365,
        p_batch_limit IN NUMBER DEFAULT 5000,
        p_processed_cnt OUT NUMBER
    ) IS
        CURSOR c_stale_wallets IS
            SELECT w.wallet_id,
                   w.customer_id,
                   w.points_balance,
                   w.tier_level,
                   c.email_addr,
                   c.internal_tax_ref
              FROM customer_wallet w
              JOIN customer_master c ON w.customer_id = c.customer_id
             WHERE w.last_activity_dt < (SYSDATE - p_cutoff_days)
               AND w.points_balance > 0
               AND ROWNUM <= p_batch_limit
               FOR UPDATE OF w.points_balance NOWAIT;

        v_expired_pts   NUMBER(12);
        v_new_tier      VARCHAR2(15);
        v_err_msg       VARCHAR2(500);
        e_locked_record EXCEPTION;
        PRAGMA EXCEPTION_INIT(e_locked_record, -54);

    BEGIN
        p_processed_cnt := 0;

        FOR rec IN c_stale_wallets LOOP
            BEGIN
                -- Retain 10% grace points for PLATINUM tier; forfeit 100% for others
                IF rec.tier_level = 'PLATINUM' THEN
                    v_expired_pts := TRUNC(rec.points_balance * 0.90);
                    v_new_tier    := 'GOLD';
                ELSE
                    v_expired_pts := rec.points_balance;
                    v_new_tier    := 'STANDARD';
                END IF;

                UPDATE customer_wallet
                   SET points_balance = points_balance - v_expired_pts,
                       tier_level     = v_new_tier,
                       updated_by     = 'SYS_NIGHTLY_EXPIRY',
                       updated_dt     = SYSDATE
                 WHERE CURRENT OF c_stale_wallets;

                INSERT INTO legacy_audit_log (
                    audit_id,
                    module_name,
                    customer_ref,
                    points_deducted,
                    old_tier,
                    new_tier,
                    event_ts
                ) VALUES (
                    seq_audit_id.NEXTVAL,
                    'PKG_LOYALTY_MAINT.PRC_EXPIRE_STALE_POINTS',
                    rec.customer_id,
                    v_expired_pts,
                    rec.tier_level,
                    v_new_tier,
                    SYSTIMESTAMP
                );

                p_processed_cnt := p_processed_cnt + 1;

                -- Commit every 500 rows to prevent undo tablespace exhaustion
                IF MOD(p_processed_cnt, 500) = 0 THEN
                    COMMIT;
                END IF;

            EXCEPTION
                WHEN e_locked_record THEN
                    INSERT INTO legacy_error_queue (cust_id, err_code, err_text, logged_dt)
                    VALUES (rec.customer_id, -54, 'Wallet locked by online checkout', SYSDATE);
                WHEN OTHERS THEN
                    v_err_msg := SUBSTR(SQLERRM, 1, 450);
                    INSERT INTO legacy_error_queue (cust_id, err_code, err_text, logged_dt)
                    VALUES (rec.customer_id, SQLCODE, v_err_msg, SYSDATE);
            END;
        END LOOP;

        COMMIT;

    EXCEPTION
        WHEN OTHERS THEN
            ROLLBACK;
            RAISE_APPLICATION_ERROR(-20088, 'Critical failure in loyalty expiry job: ' || SQLERRM);
    END PRC_EXPIRE_STALE_POINTS;

END PKG_LOYALTY_MAINT;
/
