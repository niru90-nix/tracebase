package demo.billing;

import java.io.IOException;
import java.math.BigDecimal;
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import javax.sql.DataSource;

// Capture a payment and reconcile the affected batch in one transaction.
public class LegacyBillingServlet extends HttpServlet {
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response) throws IOException {
        Connection conn = null;
        PreparedStatement payment = null;
        CallableStatement reconcile = null;
        try {
            long orderId = Long.parseLong(request.getParameter("order"));
            long batchId = Long.parseLong(request.getParameter("batch"));
            BigDecimal amount = new BigDecimal(request.getParameter("amount"));
            if (amount.signum() <= 0 || amount.scale() > 2) {
                response.sendError(400, "Invalid payment amount");
                return;
            }

            InitialContext context = new InitialContext();
            DataSource ds = (DataSource) context.lookup("java:comp/env/jdbc/Billing");
            conn = ds.getConnection();
            conn.setAutoCommit(false);
            payment = conn.prepareStatement(
                "INSERT INTO billing.payments " +
                "(order_id, amount, currency_code, payment_state) VALUES (?, ?, ?, ?)");
            payment.setLong(1, orderId);
            payment.setBigDecimal(2, amount);
            payment.setString(3, "USD");
            payment.setString(4, "CAPTURED");
            payment.executeUpdate();

            reconcile = conn.prepareCall("{call order_reconcile(?, ?)}");
            reconcile.setLong(1, batchId);
            reconcile.registerOutParameter(2, Types.INTEGER);
            reconcile.execute();
            int updated = reconcile.getInt(2);
            conn.commit();
            response.getWriter().println("Orders reconciled: " + updated);
        } catch (NumberFormatException ex) {
            response.sendError(400, "Invalid order, batch or amount");
        } catch (SQLException ex) {
            rollback(conn);
            response.sendError(500, "Payment failed");
        } catch (NamingException ex) {
            response.sendError(503, "Billing unavailable");
        } finally {
            try {
                if (reconcile != null) reconcile.close();
                if (payment != null) payment.close();
                if (conn != null) conn.close();
            } catch (SQLException ex) {
                log("JDBC cleanup failed", ex);
            }
        }
    }

    private void rollback(Connection conn) {
        try {
            if (conn != null) conn.rollback();
        } catch (SQLException ex) {
            log("Rollback failed", ex);
        }
    }
}
