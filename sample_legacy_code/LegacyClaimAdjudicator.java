package com.enterprise.legacy.claims;

import java.io.IOException;
import java.io.PrintWriter;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import javax.servlet.ServletException;
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;

/**
 * Legacy Monolithic Claim Adjudication Servlet (circa 2009)
 * Contains hardcoded DB connection strings, string-concatenated SQL,
 * and tightly coupled deductible/fraud-flag rules.
 */
public class LegacyClaimAdjudicator extends HttpServlet {

    private static final long serialVersionUID = 1L;
    // Sensitive config included intentionally to test the anonymizer scrubber
    private static final String DB_URL = "jdbc:oracle:thin:@10.240.88.14:1521:PRODCLM";
    private static final String DB_USER = "clm_admin_svc";
    private static final String DB_PASS = "Pr0dCl@im2009!";

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {

        String claimId = request.getParameter("claimId");
        String policyType = request.getParameter("policyType");
        String amountStr = request.getParameter("claimAmount");
        String adjusterIp = request.getRemoteAddr();

        response.setContentType("text/plain");
        PrintWriter out = response.getWriter();

        if (claimId == null || amountStr == null) {
            response.setStatus(HttpServletResponse.SC_BAD_REQUEST);
            out.println("ERR_MISSING_PARAMS");
            return;
        }

        double claimAmount = Double.parseDouble(amountStr);
        Connection conn = null;
        Statement stmt = null;

        try {
            Class.forName("oracle.jdbc.driver.OracleDriver");
            conn = DriverManager.getConnection(DB_URL, DB_USER, DB_PASS);
            conn.setAutoCommit(false);
            stmt = conn.createStatement();

            // Check policy status and prior claims count
            String query = "SELECT STATUS, PRIOR_CLAIMS_YR, DEDUCTIBLE_AMT FROM POLICY_MASTER WHERE POLICY_CLAIM_ID = '" + claimId + "'";
            ResultSet rs = stmt.executeQuery(query);

            if (!rs.next()) {
                out.println("REJECTED: CLAIM_NOT_FOUND");
                return;
            }

            String status = rs.getString("STATUS");
            int priorClaims = rs.getInt("PRIOR_CLAIMS_YR");
            double deductible = rs.getDouble("DEDUCTIBLE_AMT");

            if (!"ACTIVE".equalsIgnoreCase(status)) {
                updateClaimStatus(stmt, claimId, "REJECTED_INACTIVE", 0.0, adjusterIp);
                conn.commit();
                out.println("REJECTED: POLICY_INACTIVE");
                return;
            }

            // Business rule: High-value or repeat claims route to manual SIU audit
            if (claimAmount > 25000.00 || priorClaims >= 3) {
                updateClaimStatus(stmt, claimId, "HOLD_SIU_REVIEW", 0.0, adjusterIp);
                conn.commit();
                out.println("HOLD: ROUTED_TO_FRAUD_INVESTIGATION");
                return;
            }

            double payout = claimAmount - deductible;
            if ("COMPREHENSIVE_GOLD".equalsIgnoreCase(policyType)) {
                payout = claimAmount; // Deductible waived for Gold policies
            }

            if (payout <= 0) {
                updateClaimStatus(stmt, claimId, "CLOSED_BELOW_DEDUCTIBLE", 0.0, adjusterIp);
                out.println("CLOSED: AMOUNT_BELOW_DEDUCTIBLE");
            } else {
                updateClaimStatus(stmt, claimId, "APPROVED_PAYOUT", payout, adjusterIp);
                out.println("APPROVED: PAYOUT=" + payout);
            }

            conn.commit();

        } catch (Exception e) {
            if (conn != null) {
                try { conn.rollback(); } catch (SQLException ignored) {}
            }
            response.setStatus(HttpServletResponse.SC_INTERNAL_SERVER_ERROR);
            out.println("SYSTEM_ERROR: " + e.getMessage());
        } finally {
            try { if (stmt != null) stmt.close(); } catch (SQLException ignored) {}
            try { if (conn != null) conn.close(); } catch (SQLException ignored) {}
        }
    }

    private void updateClaimStatus(Statement stmt, String claimId, String newStatus, double payout, String ip)
            throws SQLException {
        String sql = "UPDATE CLAIM_TRANSACTIONS SET CLAIM_STATUS = '" + newStatus
                + "', APPROVED_AMT = " + payout
                + ", PROCESSED_BY_IP = '" + ip
                + "', UPDATED_AT = SYSDATE WHERE CLAIM_ID = '" + claimId + "'";
        stmt.executeUpdate(sql);
    }
}
