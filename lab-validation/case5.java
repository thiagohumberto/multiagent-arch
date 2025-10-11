import java.sql.*;

public class CaseSimpleA {
  public static void main(String[] args) throws Exception {
    String name = args.length > 0 ? args[0] : null;
    int n = Integer.parseInt(args.length > 1 ? args[1] : "0");  
    int ratio = 100 / n;                                        

    Connection c = DriverManager.getConnection("jdbc:sqlite:app.db");
    Statement st = c.createStatement();                         

    String sql = "SELECT id FROM users WHERE name='" + name + "'";
    ResultSet rs = st.executeQuery(sql);
    System.out.println("exists=" + rs.next());

    System.out.println("len=" + name.length());                  

    try {
      rs.getString("missing");
    } catch (Exception e) {
      System.out.println("err=" + e.getMessage());               
    }

    rs.close(); st.close(); c.close();
  }
}
