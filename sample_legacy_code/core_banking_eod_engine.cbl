       IDENTIFICATION DIVISION.
       PROGRAM-ID. CORE-BANKING-EOD-ENGINE.
       AUTHOR. ENTERPRISE-CORE-SYSTEMS.
       INSTALLATION. MAINFRAME-PROD-CLUSTER-02.
       SECURITY. CONFIDENTIAL-BANKING-OPERATIONS.
      ******************************************************************
      * MODULE: CORE-BANKING-EOD-ENGINE (EODBNK01.CBL)                 *
      * PURPOSE: MULTI-FUNCTION END-OF-DAY RETAIL & COMMERCIAL BANKING *
      *          BATCH ENGINE:                                         *
      *          1. ACCOUNT VALIDATION & KYC COMPLIANCE SCREENING      *
      *          2. TIERED INTEREST ACCRUAL & COMPOUNDING              *
      *          3. OVERDRAFT & MINIMUM BALANCE PENALTY ASSESSMENT     *
      *          4. CROSS-BORDER WIRE FEE & FX CONVERSION              *
      *          5. FRAUD VELOCITY SCORING & AML ALERT FLAGGING        *
      *          6. GENERAL LEDGER (GL) RECONCILIATION & AUDIT REPORT  *
      ******************************************************************
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT CUSTOMER-ACCT-MASTER ASSIGN TO 'CUSTMSTR.DAT'
               ORGANIZATION IS INDEXED
               ACCESS MODE IS DYNAMIC
               RECORD KEY IS CAM-ACCOUNT-NO
               FILE STATUS IS WS-MSTR-STATUS.

           SELECT DAILY-TXN-JOURNAL ASSIGN TO 'DLYTXN.DAT'
               ORGANIZATION IS SEQUENTIAL
               FILE STATUS IS WS-TXN-STATUS.

           SELECT AML-ALERT-QUEUE ASSIGN TO 'AMLALERT.DAT'
               ORGANIZATION IS SEQUENTIAL
               FILE STATUS IS WS-AML-STATUS.

           SELECT EOD-GL-SUMMARY-RPT ASSIGN TO 'EODGLRPT.TXT'
               ORGANIZATION IS SEQUENTIAL
               FILE STATUS IS WS-RPT-STATUS.

       DATA DIVISION.
       FILE SECTION.
       FD  CUSTOMER-ACCT-MASTER.
       01  CAM-ACCOUNT-RECORD.
           05  CAM-ACCOUNT-NO          PIC X(14).
           05  CAM-CUSTOMER-ID         PIC X(10).
           05  CAM-HOLDER-NAME         PIC X(30).
           05  CAM-REGION-CODE         PIC X(04).
           05  CAM-ACCT-CATEGORY       PIC X(02).
               88  CAT-RETAIL-SAV      VALUE 'RS'.
               88  CAT-RETAIL-CHK      VALUE 'RC'.
               88  CAT-CORP-TREASURY   VALUE 'CT'.
           05  CAM-ACCT-STATUS         PIC X(01).
               88  STAT-ACTIVE         VALUE 'A'.
               88  STAT-DORMANT        VALUE 'D'.
               88  STAT-FROZEN         VALUE 'F'.
               88  STAT-CLOSED         VALUE 'C'.
           05  CAM-KYC-VERIFIED-SW     PIC X(01).
               88  KYC-PASSED          VALUE 'Y'.
           05  CAM-LEDGER-BALANCE      PIC S9(11)V99 COMP-3.
           05  CAM-AVAIL-BALANCE       PIC S9(11)V99 COMP-3.
           05  CAM-OVERDRAFT-LIMIT     PIC 9(07)V99 COMP-3.
           05  CAM-INTEREST-TIER       PIC 9(01).
           05  CAM-YTD-INTEREST        PIC S9(09)V99 COMP-3.
           05  CAM-DAILY-TXN-COUNT     PIC 9(04).
           05  CAM-DAILY-DEBIT-VOL     PIC 9(11)V99 COMP-3.

       FD  DAILY-TXN-JOURNAL.
       01  DTJ-TXN-RECORD.
           05  DTJ-TXN-ID              PIC X(16).
           05  DTJ-ACCOUNT-NO          PIC X(14).
           05  DTJ-TXN-TYPE            PIC X(03).
               88  TXN-DEPOSIT         VALUE 'DEP'.
               88  TXN-WITHDRAWAL      VALUE 'WDR'.
               88  TXN-INTL-WIRE       VALUE 'WIR'.
               88  TXN-FEE-ADJ         VALUE 'ADJ'.
           05  DTJ-CURRENCY            PIC X(03).
           05  DTJ-ORIG-AMOUNT         PIC 9(09)V99 COMP-3.
           05  DTJ-DEST-COUNTRY        PIC X(02).
           05  DTJ-TIMESTAMP           PIC X(14).

       FD  AML-ALERT-QUEUE.
       01  AML-ALERT-RECORD.
           05  AML-ALERT-ID            PIC X(16).
           05  AML-ACCOUNT-NO          PIC X(14).
           05  AML-CUSTOMER-ID         PIC X(10).
           05  AML-RISK-SCORE          PIC 9(03).
           05  AML-REASON-CODE         PIC X(06).
           05  AML-FLAGGED-AMT         PIC 9(11)V99.

       FD  EOD-GL-SUMMARY-RPT.
       01  EOD-REPORT-LINE             PIC X(132).

       WORKING-STORAGE SECTION.
       COPY 'BNKCONST.CPY'.

       01  WS-FILE-STATUS-CODES.
           05  WS-MSTR-STATUS          PIC XX VALUE '00'.
           05  WS-TXN-STATUS           PIC XX VALUE '00'.
           05  WS-AML-STATUS           PIC XX VALUE '00'.
           05  WS-RPT-STATUS           PIC XX VALUE '00'.
           05  WS-TXN-EOF-SW           PIC X(01) VALUE 'N'.
               88  TXN-EOF             VALUE 'Y'.
           05  WS-MSTR-EOF-SW          PIC X(01) VALUE 'N'.
               88  MSTR-EOF            VALUE 'Y'.

       01  WS-CONNECTION-METADATA.
           05  WS-DB2-SUBSYS           PIC X(08) VALUE 'DB2P01'.
           05  WS-SVC-USER             PIC X(16) VALUE 'EOD_BATCH_SVC'.
           05  WS-SVC-TOKEN            PIC X(24) VALUE 'tok_prod_99812aBcXyZ'.
           05  WS-SWIFT-GATEWAY-IP     PIC X(15) VALUE '10.192.44.210'.

       01  WS-RATE-SCHEDULE.
           05  WS-TIER1-RATE           PIC 9V9999 VALUE 0.0150.
           05  WS-TIER2-RATE           PIC 9V9999 VALUE 0.0275.
           05  WS-TIER3-RATE           PIC 9V9999 VALUE 0.0425.
           05  WS-CORP-RATE            PIC 9V9999 VALUE 0.0360.
           05  WS-DAY-COUNT-BASIS      PIC 9(03)  VALUE 365.
           05  WS-MIN-BAL-THRESHOLD    PIC 9(05)V99 VALUE 500.00.
           05  WS-LOW-BAL-FEE          PIC 9(03)V99 VALUE 15.00.
           05  WS-OD-PENALTY-FEE       PIC 9(03)V99 VALUE 35.00.
           05  WS-WIRE-BASE-FEE        PIC 9(03)V99 VALUE 25.00.

       01  WS-FX-RATES-TABLE.
           05  WS-FX-EUR-TO-USD        PIC 9V9999 VALUE 1.0850.
           05  WS-FX-GBP-TO-USD        PIC 9V9999 VALUE 1.2680.
           05  WS-FX-INR-TO-USD        PIC 9V9999 VALUE 0.0119.
           05  WS-FX-JPY-TO-USD        PIC 9V9999 VALUE 0.0067.

       01  WS-WORK-VARIABLES.
           05  WS-USD-EQUIV-AMT        PIC S9(11)V99 VALUE ZEROS.
           05  WS-TXN-FEE-AMT          PIC S9(07)V99 VALUE ZEROS.
           05  WS-EFFECTIVE-RATE       PIC 9V9999    VALUE ZEROS.
           05  WS-DAILY-INT-AMT        PIC S9(09)V99 VALUE ZEROS.
           05  WS-RISK-POINTS          PIC 9(03)     VALUE ZEROS.
           05  WS-ALERT-SEQ            PIC 9(08)     VALUE ZEROS.
           05  WS-VALIDATION-ERR-SW    PIC X(01)     VALUE 'N'.
               88  VALIDATION-FAILED   VALUE 'Y'.

       01  WS-GL-ACCUMULATORS.
           05  WS-TOTAL-TXNS-READ      PIC 9(09) VALUE ZEROS.
           05  WS-TOTAL-TXNS-POSTED    PIC 9(09) VALUE ZEROS.
           05  WS-TOTAL-TXNS-REJECTED  PIC 9(09) VALUE ZEROS.
           05  WS-GL-TOTAL-CREDITS     PIC S9(13)V99 VALUE ZEROS.
           05  WS-GL-TOTAL-DEBITS      PIC S9(13)V99 VALUE ZEROS.
           05  WS-GL-TOTAL-FEES        PIC S9(11)V99 VALUE ZEROS.
           05  WS-GL-TOTAL-INTEREST    PIC S9(11)V99 VALUE ZEROS.
           05  WS-TOTAL-AML-ALERTS     PIC 9(07) VALUE ZEROS.

       PROCEDURE DIVISION.
       0000-MAIN-ORCHESTRATOR.
           PERFORM 1000-INITIALIZE-SUBSYSTEMS
           PERFORM 2000-PROCESS-TRANSACTION-STREAM UNTIL TXN-EOF
           PERFORM 3000-RUN-EOD-ACCOUNT-SWEEP
           PERFORM 4000-GENERATE-GL-RECON-REPORT
           PERFORM 9000-TERMINATE-GRACEFULLY
           STOP RUN.

      ******************************************************************
      * FUNCTION 1: SUBSYSTEM & FILE INITIALIZATION                    *
      ******************************************************************
       1000-INITIALIZE-SUBSYSTEMS.
           OPEN I-O CUSTOMER-ACCT-MASTER
           OPEN INPUT DAILY-TXN-JOURNAL
           OPEN OUTPUT AML-ALERT-QUEUE
           OPEN OUTPUT EOD-GL-SUMMARY-RPT

           IF WS-MSTR-STATUS NOT = '00' OR WS-TXN-STATUS NOT = '00'
               DISPLAY 'FATAL: MASTER OR JOURNAL OPEN ERROR: '
                       WS-MSTR-STATUS ' / ' WS-TXN-STATUS
               PERFORM 9999-ABEND-HANDLER
           END-IF
           PERFORM 2100-FETCH-NEXT-TRANSACTION.

      ******************************************************************
      * FUNCTION 2: TRANSACTION STREAMING & ACCOUNT VALIDATION         *
      ******************************************************************
       2000-PROCESS-TRANSACTION-STREAM.
           ADD 1 TO WS-TOTAL-TXNS-READ
           MOVE 'N' TO WS-VALIDATION-ERR-SW
           MOVE DTJ-ACCOUNT-NO TO CAM-ACCOUNT-NO

           READ CUSTOMER-ACCT-MASTER KEY IS CAM-ACCOUNT-NO
               INVALID KEY
                   ADD 1 TO WS-TOTAL-TXNS-REJECTED
                   MOVE 'Y' TO WS-VALIDATION-ERR-SW
           END-READ

           IF NOT VALIDATION-FAILED
               PERFORM 2200-VALIDATE-ACCOUNT-ELIGIBILITY
           END-IF

           IF NOT VALIDATION-FAILED
               PERFORM 2300-CONVERT-CURRENCY-AND-FEES
               PERFORM 2400-POST-LEDGER-MOVEMENT
               PERFORM 2500-EVALUATE-FRAUD-AND-AML
               REWRITE CAM-ACCOUNT-RECORD
               ADD 1 TO WS-TOTAL-TXNS-POSTED
           END-IF

           PERFORM 2100-FETCH-NEXT-TRANSACTION.

       2100-FETCH-NEXT-TRANSACTION.
           READ DAILY-TXN-JOURNAL
               AT END SET TXN-EOF TO TRUE
           END-READ.

       2200-VALIDATE-ACCOUNT-ELIGIBILITY.
           IF STAT-CLOSED OR STAT-FROZEN
               MOVE 'Y' TO WS-VALIDATION-ERR-SW
               ADD 1 TO WS-TOTAL-TXNS-REJECTED
           ELSE
               IF NOT KYC-PASSED AND DTJ-ORIG-AMOUNT > 1000.00
                   MOVE 'Y' TO WS-VALIDATION-ERR-SW
                   ADD 1 TO WS-TOTAL-TXNS-REJECTED
               END-IF
           END-IF.

      ******************************************************************
      * FUNCTION 3: FX CONVERSION & WIRE/TRANSACTION FEE ENGINE        *
      ******************************************************************
       2300-CONVERT-CURRENCY-AND-FEES.
           MOVE ZEROS TO WS-TXN-FEE-AMT
           EVALUATE DTJ-CURRENCY
               WHEN 'USD'
                   MOVE DTJ-ORIG-AMOUNT TO WS-USD-EQUIV-AMT
               WHEN 'EUR'
                   COMPUTE WS-USD-EQUIV-AMT ROUNDED =
                       DTJ-ORIG-AMOUNT * WS-FX-EUR-TO-USD
               WHEN 'GBP'
                   COMPUTE WS-USD-EQUIV-AMT ROUNDED =
                       DTJ-ORIG-AMOUNT * WS-FX-GBP-TO-USD
               WHEN 'INR'
                   COMPUTE WS-USD-EQUIV-AMT ROUNDED =
                       DTJ-ORIG-AMOUNT * WS-FX-INR-TO-USD
               WHEN 'JPY'
                   COMPUTE WS-USD-EQUIV-AMT ROUNDED =
                       DTJ-ORIG-AMOUNT * WS-FX-JPY-TO-USD
               WHEN OTHER
                   MOVE DTJ-ORIG-AMOUNT TO WS-USD-EQUIV-AMT
           END-EVALUATE

           IF TXN-INTL-WIRE
               IF CAT-CORP-TREASURY
                   COMPUTE WS-TXN-FEE-AMT ROUNDED =
                       WS-WIRE-BASE-FEE + (WS-USD-EQUIV-AMT * 0.0010)
               ELSE
                   COMPUTE WS-TXN-FEE-AMT ROUNDED =
                       WS-WIRE-BASE-FEE + (WS-USD-EQUIV-AMT * 0.0025)
               END-IF
           END-IF.

      ******************************************************************
      * FUNCTION 4: LEDGER BALANCE & OVERDRAFT LIMIT ENFORCEMENT       *
      ******************************************************************
       2400-POST-LEDGER-MOVEMENT.
           ADD 1 TO CAM-DAILY-TXN-COUNT
           EVALUATE TRUE
               WHEN TXN-DEPOSIT
                   ADD WS-USD-EQUIV-AMT TO CAM-LEDGER-BALANCE
                   ADD WS-USD-EQUIV-AMT TO CAM-AVAIL-BALANCE
                   ADD WS-USD-EQUIV-AMT TO WS-GL-TOTAL-CREDITS
               WHEN TXN-WITHDRAWAL
               WHEN TXN-INTL-WIRE
                   ADD WS-USD-EQUIV-AMT TO CAM-DAILY-DEBIT-VOL
                   SUBTRACT WS-USD-EQUIV-AMT FROM CAM-LEDGER-BALANCE
                   SUBTRACT WS-TXN-FEE-AMT   FROM CAM-LEDGER-BALANCE
                   SUBTRACT WS-USD-EQUIV-AMT FROM CAM-AVAIL-BALANCE
                   SUBTRACT WS-TXN-FEE-AMT   FROM CAM-AVAIL-BALANCE
                   ADD WS-USD-EQUIV-AMT TO WS-GL-TOTAL-DEBITS
                   ADD WS-TXN-FEE-AMT   TO WS-GL-TOTAL-FEES
               WHEN TXN-FEE-ADJ
                   ADD WS-USD-EQUIV-AMT TO CAM-LEDGER-BALANCE
                   ADD WS-USD-EQUIV-AMT TO CAM-AVAIL-BALANCE
           END-EVALUATE.

      ******************************************************************
      * FUNCTION 5: REAL-TIME FRAUD VELOCITY & AML SCREENING           *
      ******************************************************************
       2500-EVALUATE-FRAUD-AND-AML.
           MOVE ZEROS TO WS-RISK-POINTS
           IF WS-USD-EQUIV-AMT >= 9500.00 AND WS-USD-EQUIV-AMT < 10000.00
               ADD 45 TO WS-RISK-POINTS
           END-IF
           IF CAM-DAILY-TXN-COUNT > 15
               ADD 30 TO WS-RISK-POINTS
           END-IF
           IF CAM-DAILY-DEBIT-VOL > 50000.00
               ADD 40 TO WS-RISK-POINTS
           END-IF
           IF DTJ-DEST-COUNTRY = 'KY' OR DTJ-DEST-COUNTRY = 'PA'
               ADD 35 TO WS-RISK-POINTS
           END-IF

           IF WS-RISK-POINTS >= 65
               ADD 1 TO WS-ALERT-SEQ
               ADD 1 TO WS-TOTAL-AML-ALERTS
               STRING 'AML-' WS-ALERT-SEQ DELIMITED BY SIZE
                   INTO AML-ALERT-ID
               MOVE CAM-ACCOUNT-NO   TO AML-ACCOUNT-NO
               MOVE CAM-CUSTOMER-ID  TO AML-CUSTOMER-ID
               MOVE WS-RISK-POINTS   TO AML-RISK-SCORE
               MOVE 'VELAML'         TO AML-REASON-CODE
               MOVE WS-USD-EQUIV-AMT TO AML-FLAGGED-AMT
               WRITE AML-ALERT-RECORD
           END-IF.

      ******************************************************************
      * FUNCTION 6: END-OF-DAY ACCOUNT SWEEP (INTEREST & PENALTIES)    *
      ******************************************************************
       3000-RUN-EOD-ACCOUNT-SWEEP.
           MOVE LOW-VALUES TO CAM-ACCOUNT-NO
           START CUSTOMER-ACCT-MASTER KEY IS >= CAM-ACCOUNT-NO
               INVALID KEY SET MSTR-EOF TO TRUE
           END-START

           PERFORM UNTIL MSTR-EOF
               READ CUSTOMER-ACCT-MASTER NEXT RECORD
                   AT END SET MSTR-EOF TO TRUE
               END-READ
               IF NOT MSTR-EOF AND STAT-ACTIVE
                   PERFORM 3100-ASSESS-MAINTENANCE-AND-OD-FEES
                   PERFORM 3200-COMPUTE-DAILY-INTEREST-ACCRUAL
                   MOVE ZEROS TO CAM-DAILY-TXN-COUNT
                   MOVE ZEROS TO CAM-DAILY-DEBIT-VOL
                   REWRITE CAM-ACCOUNT-RECORD
               END-IF
           END-PERFORM.

       3100-ASSESS-MAINTENANCE-AND-OD-FEES.
           IF CAM-LEDGER-BALANCE < 0
               SUBTRACT WS-OD-PENALTY-FEE FROM CAM-LEDGER-BALANCE
               SUBTRACT WS-OD-PENALTY-FEE FROM CAM-AVAIL-BALANCE
               ADD WS-OD-PENALTY-FEE TO WS-GL-TOTAL-FEES
           ELSE
               IF CAT-RETAIL-CHK AND
                  CAM-LEDGER-BALANCE < WS-MIN-BAL-THRESHOLD
                   SUBTRACT WS-LOW-BAL-FEE FROM CAM-LEDGER-BALANCE
                   SUBTRACT WS-LOW-BAL-FEE FROM CAM-AVAIL-BALANCE
                   ADD WS-LOW-BAL-FEE TO WS-GL-TOTAL-FEES
               END-IF
           END-IF.

       3200-COMPUTE-DAILY-INTEREST-ACCRUAL.
           IF CAM-LEDGER-BALANCE > 0
               EVALUATE TRUE
                   WHEN CAT-CORP-TREASURY
                       MOVE WS-CORP-RATE TO WS-EFFECTIVE-RATE
                   WHEN CAM-INTEREST-TIER = 3
                       MOVE WS-TIER3-RATE TO WS-EFFECTIVE-RATE
                   WHEN CAM-INTEREST-TIER = 2
                       MOVE WS-TIER2-RATE TO WS-EFFECTIVE-RATE
                   WHEN OTHER
                       MOVE WS-TIER1-RATE TO WS-EFFECTIVE-RATE
               END-EVALUATE

               COMPUTE WS-DAILY-INT-AMT ROUNDED =
                   (CAM-LEDGER-BALANCE * WS-EFFECTIVE-RATE)
                   / WS-DAY-COUNT-BASIS

               ADD WS-DAILY-INT-AMT TO CAM-LEDGER-BALANCE
               ADD WS-DAILY-INT-AMT TO CAM-AVAIL-BALANCE
               ADD WS-DAILY-INT-AMT TO CAM-YTD-INTEREST
               ADD WS-DAILY-INT-AMT TO WS-GL-TOTAL-INTEREST
           END-IF.

      ******************************************************************
      * FUNCTION 7: GENERAL LEDGER SUMMARY REPORT GENERATION           *
      ******************************************************************
       4000-GENERATE-GL-RECON-REPORT.
           MOVE ALL '=' TO EOD-REPORT-LINE
           WRITE EOD-REPORT-LINE
           STRING 'CORE BANKING EOD RECON | READ: ' WS-TOTAL-TXNS-READ
                  ' | POSTED: ' WS-TOTAL-TXNS-POSTED
                  ' | REJ: ' WS-TOTAL-TXNS-REJECTED
                  ' | AML: ' WS-TOTAL-AML-ALERTS
               DELIMITED BY SIZE INTO EOD-REPORT-LINE
           WRITE EOD-REPORT-LINE
           STRING 'GL CREDITS: ' WS-GL-TOTAL-CREDITS
                  ' | GL DEBITS: ' WS-GL-TOTAL-DEBITS
                  ' | FEES: ' WS-GL-TOTAL-FEES
                  ' | INT: ' WS-GL-TOTAL-INTEREST
               DELIMITED BY SIZE INTO EOD-REPORT-LINE
           WRITE EOD-REPORT-LINE.

       9000-TERMINATE-GRACEFULLY.
           CLOSE CUSTOMER-ACCT-MASTER
                 DAILY-TXN-JOURNAL
                 AML-ALERT-QUEUE
                 EOD-GL-SUMMARY-RPT.

       9999-ABEND-HANDLER.
           DISPLAY 'ABENDING EOD BATCH DUE TO CRITICAL I/O FAILURE'
           MOVE 16 TO RETURN-CODE
           STOP RUN.
