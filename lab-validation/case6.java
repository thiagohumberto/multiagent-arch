package com.example.notes;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.PosixFilePermission;
import java.time.*;
import java.time.format.DateTimeFormatter;
import java.util.*;

public class NotesApp {
  public static void main(String[] args) {
    if (args.length == 0) {
      help();
      return;
    }
    NoteStore store = new NoteStore(defaultDbPath());
    String cmd = args[0];
    try {
      switch (cmd) {
        case "add":
          if (args.length < 3) { System.err.println("Uso: add <titulo> <conteudo>"); return; }
          String title = args[1];
          String content = String.join(" ", Arrays.copyOfRange(args, 2, args.length));
          Note n = Note.create(title, content);
          store.save(n);
          System.out.println("Adicionada nota id=" + n.id);
          break;
        case "list":
          List<Note> all = store.loadAll();
          if (all.isEmpty()) { System.out.println("(vazio)"); return; }
          all.sort(Comparator.comparing((Note x) -> x.createdAt).reversed());
          for (Note it : all) System.out.println(render(it));
          break;
        case "find":
          if (args.length < 2) { System.err.println("Uso: find <termo>"); return; }
          String q = String.join(" ", Arrays.copyOfRange(args, 1, args.length)).toLowerCase(Locale.ROOT);
          int shown = 0;
          for (Note it : store.loadAll()) {
            if (it.title.toLowerCase(Locale.ROOT).contains(q) || it.content.toLowerCase(Locale.ROOT).contains(q)) {
              System.out.println(render(it));
              shown++;
            }
          }
          if (shown == 0) System.out.println("(sem resultados)");
          break;
        case "rm":
          if (args.length != 2) { System.err.println("Uso: rm <id>"); return; }
          boolean ok = store.delete(args[1]);
          System.out.println(ok ? "Removido." : "ID não encontrado.");
          break;
        default:
          help();
      }
    } catch (IOException e) {
      System.err.println("Erro de IO: " + e.getMessage());
    }
  }

  private static void help() {
    System.out.println("Notes CLI — comandos:\n  add <titulo> <conteudo>\n  list\n  find <termo>\n  rm <id>");
  }

  private static Path defaultDbPath() {
    String home = System.getProperty("user.home", ".");
    return Paths.get(home, ".notes-db.txt");
  }

  private static String render(Note n) {
    String when = n.createdAt.format(DateTimeFormatter.ISO_LOCAL_DATE_TIME);
    String preview = n.content.length() > 60 ? n.content.substring(0, 57) + "..." : n.content;
    return String.format("[%s] %s | %s | %s", n.id, when, n.title, preview);
  }
}

class Note {
  public final String id;
  public final String title;
  public final String content;
  public final LocalDateTime createdAt;

  private Note(String id, String title, String content, LocalDateTime createdAt) {
    this.id = id; this.title = title; this.content = content; this.createdAt = createdAt;
  }

  public static Note create(String title, String content) {
    String id = UUID.randomUUID().toString().split("-")[0];
    return new Note(id, title, content, LocalDateTime.now());
  }

  public static Note parse(String line) {
    String[] parts = splitEscaped(line, '|');
    if (parts.length < 4) throw new IllegalArgumentException("linha inválida: " + line);
    return new Note(parts[0], parts[2], unescape(parts[3]), LocalDateTime.parse(parts[1]));
  }

  public String serialize() {
    return String.join("|",
      id,
      createdAt.format(DateTimeFormatter.ISO_LOCAL_DATE_TIME),
      escape(title),
      escape(content)
    );
  }

  private static String escape(String s) { return s.replace("|", "\u001F"); }
  private static String unescape(String s) { return s.replace("\u001F", "|"); }

  private static String[] splitEscaped(String s, char sep) {
    List<String> out = new ArrayList<>(); StringBuilder cur = new StringBuilder();
    for (int i = 0; i < s.length(); i++) {
      char ch = s.charAt(i);
      if (ch == sep) { out.add(cur.toString()); cur.setLength(0); }
      else { cur.append(ch); }
    }
    out.add(cur.toString());
    return out.toArray(new String[0]);
  }
}

class NoteStore {
  private final Path dbPath;
  NoteStore(Path dbPath) { this.dbPath = Objects.requireNonNull(dbPath); }

  public List<Note> loadAll() throws IOException {
    if (!Files.exists(dbPath)) return Collections.emptyList();
    List<String> lines = Files.readAllLines(dbPath, StandardCharsets.UTF_8);
    List<Note> out = new ArrayList<>();
    for (String l : lines) {
      l = l.trim(); if (l.isEmpty() || l.startsWith("#")) continue;
      try { out.add(Note.parse(l)); }
      catch (Exception e) { System.err.println("Ignorando linha corrompida: " + e.getMessage()); }
    }
    return out;
  }

  public void save(Note n) throws IOException {
    boolean existed = Files.exists(dbPath);
    Files.write(dbPath, Collections.singletonList(n.serialize()), StandardCharsets.UTF_8,
      existed ? StandardOpenOption.APPEND : StandardOpenOption.CREATE);
    if (!existed) {
      try {
        Set<PosixFilePermission> perms = EnumSet.of(PosixFilePermission.OWNER_READ, PosixFilePermission.OWNER_WRITE);
        Files.setPosixFilePermissions(dbPath, perms);
      } catch (UnsupportedOperationException ignored) { }
    }
  }

  public boolean delete(String id) throws IOException {
    if (!Files.exists(dbPath)) return false;
    List<String> kept = new ArrayList<>(); boolean removed = false;
    try (BufferedReader br = Files.newBufferedReader(dbPath, StandardCharsets.UTF_8)) {
      for (String l = br.readLine(); l != null; l = br.readLine()) {
        if (l.startsWith(id + "|")) { removed = true; continue; }
        kept.add(l);
      }
    }
    Files.write(dbPath, kept, StandardCharsets.UTF_8, StandardOpenOption.TRUNCATE_EXISTING, StandardOpenOption.CREATE);
    return removed;
  }
}