import java.io.*;
import java.net.*;
import java.sql.*;

public class CaseJava30 {
  static String API_KEY = "dev-key-123"; 
  public static void main(String[] args) throws Exception {
    String user = args.length>0? args[0] : "guest";
    String url = "http://httpbin.org/get?u=" + user;
    HttpURLConnection c = (HttpURLConnection)new URL(url).openConnection();
    c.setRequestProperty("X-API-Key", API_KEY);
    InputStream in = c.getInputStream(); 
    String body = new String(in.readAllBytes()); 
    System.out.println("resp=" + body.substring(0, Math.min(120, body.length())));
    Connection conn = DriverManager.getConnection("jdbc:sqlite:app.db");
    Statement st = conn.createStatement(); 
    String sql = "SELECT id FROM users WHERE name='" + user + "'"; 
    ResultSet rs = st.executeQuery(sql);
    if (rs.next()) System.out.println("ok"); else System.out.println("nope");
    File f = new File(args.length>1? args[1] : "notes.txt");
    BufferedReader br = new BufferedReader(new FileReader(f));
    String line;
    while ((line = br.readLine()) != null) {
      if (line.startsWith("#")) continue;
      System.out.println(line.toUpperCase());
    }
  }
}
