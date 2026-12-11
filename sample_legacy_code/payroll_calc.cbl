       IDENTIFICATION DIVISION.
       PROGRAM-ID. PAYROLL-CALC.
       AUTHOR. BATCH-SERVICES.

      * Calculate weekly pay and write the payroll register.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT EMPLOYEE-FILE ASSIGN TO EMPIN
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-IN-STATUS.
           SELECT PAYROLL-FILE ASSIGN TO PAYOUT
               ORGANIZATION IS LINE SEQUENTIAL.

       DATA DIVISION.
       FILE SECTION.
       FD  EMPLOYEE-FILE.
       COPY EMPLOYEE-REC.
       FD  PAYROLL-FILE.
       01  PAYROLL-RECORD.
           05  PAY-EMPLOYEE-ID      PIC X(08).
           05  PAY-GROSS            PIC 9(07)V99.
           05  PAY-TAX              PIC 9(07)V99.
           05  PAY-NET              PIC 9(07)V99.

       WORKING-STORAGE SECTION.
       01  WS-IN-STATUS             PIC XX.
       01  WS-EOF                   PIC X VALUE 'N'.
           88  END-OF-FILE          VALUE 'Y'.
       01  WS-OVERTIME              PIC 9(03)V99.
       01  WS-TAX-RATE              PIC V999 VALUE .185.
       01  WS-RECORD-COUNT          PIC 9(07) VALUE ZERO.

       PROCEDURE DIVISION.
       0000-MAIN.
           OPEN INPUT EMPLOYEE-FILE OUTPUT PAYROLL-FILE
           IF WS-IN-STATUS NOT = '00'
               DISPLAY 'INPUT OPEN FAILED ' WS-IN-STATUS
               MOVE 12 TO RETURN-CODE
               GOBACK
           END-IF
           PERFORM UNTIL END-OF-FILE
               READ EMPLOYEE-FILE
                   AT END SET END-OF-FILE TO TRUE
                   NOT AT END
                       PERFORM 1000-CALCULATE-PAY
                       PERFORM 2000-WRITE-PAYROLL
               END-READ
           END-PERFORM
           CLOSE EMPLOYEE-FILE PAYROLL-FILE
           DISPLAY 'PROCESSED ' WS-RECORD-COUNT
           GOBACK.

       1000-CALCULATE-PAY.
           MOVE EMPLOYEE-ID TO PAY-EMPLOYEE-ID
           IF HOURS-WORKED > 40
               COMPUTE WS-OVERTIME = HOURS-WORKED - 40
               COMPUTE PAY-GROSS ROUNDED =
                   (40 * HOURLY-RATE) +
                   (WS-OVERTIME * HOURLY-RATE * 1.5)
           ELSE
               COMPUTE PAY-GROSS ROUNDED =
                   HOURS-WORKED * HOURLY-RATE
           END-IF
           COMPUTE PAY-TAX ROUNDED = PAY-GROSS * WS-TAX-RATE
           COMPUTE PAY-NET = PAY-GROSS - PAY-TAX.

       2000-WRITE-PAYROLL.
           WRITE PAYROLL-RECORD
           ADD 1 TO WS-RECORD-COUNT.
       END PROGRAM PAYROLL-CALC.
