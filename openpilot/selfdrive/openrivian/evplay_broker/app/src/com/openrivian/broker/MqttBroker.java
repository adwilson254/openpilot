package com.openrivian.broker;

import java.io.DataInputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CopyOnWriteArrayList;

/** Minimal MQTT 3.1.1 broker for QoS 0 telemetry. */
final class MqttBroker {
  private final int port;
  private final Map<String, CopyOnWriteArrayList<Client>> subscriptions = new ConcurrentHashMap<>();
  private volatile boolean running;
  private ServerSocket server;

  MqttBroker(int port) {
    this.port = port;
  }

  void start() throws IOException {
    server = new ServerSocket();
    server.setReuseAddress(true);
    server.bind(new InetSocketAddress("0.0.0.0", port));
    running = true;
    Thread accept = new Thread(new Runnable() {
      @Override
      public void run() {
        acceptLoop();
      }
    }, "mqtt-accept");
    accept.setDaemon(true);
    accept.start();
  }

  void stop() {
    running = false;
    try {
      if (server != null) server.close();
    } catch (IOException ignored) {
    }
  }

  private void acceptLoop() {
    while (running) {
      try {
        Socket socket = server.accept();
        socket.setTcpNoDelay(true);
        Client client = new Client(socket);
        Thread thread = new Thread(client, "mqtt-client");
        thread.setDaemon(true);
        thread.setDaemon(true);
        thread.start();
      } catch (IOException e) {
        if (running) {
          // Keep listening after a single failed accept.
        }
      }
    }
  }

  private final class Client implements Runnable {
    private final Socket socket;
    private final OutputStream out;
    private final List<String> filters = new ArrayList<>();

    Client(Socket socket) throws IOException {
      this.socket = socket;
      this.out = socket.getOutputStream();
    }

    @Override
    public void run() {
      try {
        DataInputStream in = new DataInputStream(socket.getInputStream());
        while (running && !socket.isClosed()) {
          int header = in.read();
          if (header < 0) break;
          int type = (header >> 4) & 0x0f;
          int remaining = readRemaining(in);
          byte[] body = in.readNBytes(remaining);
          if (body.length != remaining) break;
          if (type == 1) {
            writePacket(0x20, new byte[] {0x00, 0x00});
          } else if (type == 3) {
            handlePublish(body);
          } else if (type == 8) {
            handleSubscribe(body);
          } else if (type == 12) {
            writePacket(0xd0, new byte[0]);
          } else if (type == 14) {
            break;
          }
        }
      } catch (IOException ignored) {
      } finally {
        close();
      }
    }

    private void handlePublish(byte[] body) throws IOException {
      if (body.length < 2) return;
      int topicLen = ((body[0] & 0xff) << 8) | (body[1] & 0xff);
      if (body.length < 2 + topicLen) return;
      String topic = new String(body, 2, topicLen);
      byte[] payload = new byte[body.length - 2 - topicLen];
      System.arraycopy(body, 2 + topicLen, payload, 0, payload.length);
      java.util.LinkedHashSet<Client> recipients = new java.util.LinkedHashSet<>();
      for (CopyOnWriteArrayList<Client> clients : subscriptions.values()) {
        for (Client client : clients) {
          if (client.matches(topic)) recipients.add(client);
        }
      }
      for (Client client : recipients) {
        try {
          client.writePacket(0x30, body);
        } catch (IOException ignored) {
        }
      }
    }

    private void handleSubscribe(byte[] body) throws IOException {
      if (body.length < 2) return;
      int packetIdHi = body[0] & 0xff;
      int packetIdLo = body[1] & 0xff;
      int offset = 2;
      List<Byte> codes = new ArrayList<>();
      while (offset + 2 <= body.length) {
        int len = ((body[offset] & 0xff) << 8) | (body[offset + 1] & 0xff);
        offset += 2;
        if (offset + len + 1 > body.length) break;
        String filter = new String(body, offset, len);
        offset += len + 1; // filter plus requested QoS
        filters.add(filter);
        subscriptions.computeIfAbsent(filter, key -> new CopyOnWriteArrayList<>()).addIfAbsent(this);
        codes.add((byte) 0x00);
      }
      byte[] ack = new byte[2 + codes.size()];
      ack[0] = (byte) packetIdHi;
      ack[1] = (byte) packetIdLo;
      for (int i = 0; i < codes.size(); i++) ack[2 + i] = codes.get(i);
      writePacket(0x90, ack);
    }

    private boolean matches(String topic) {
      for (String filter : filters) {
        if (topicMatches(filter, topic)) return true;
      }
      return false;
    }

    private synchronized void writePacket(int header, byte[] body) throws IOException {
      out.write(header);
      writeRemaining(out, body.length);
      out.write(body);
      out.flush();
    }

    private void close() {
      for (String filter : filters) {
        CopyOnWriteArrayList<Client> clients = subscriptions.get(filter);
        if (clients != null) clients.remove(this);
      }
      try {
        socket.close();
      } catch (IOException ignored) {
      }
    }
  }

  private static boolean topicMatches(String filter, String topic) {
    String[] f = filter.split("/", -1);
    String[] t = topic.split("/", -1);
    for (int i = 0; i < f.length; i++) {
      if (f[i].equals("#")) return true;
      if (i >= t.length) return false;
      if (!f[i].equals("+") && !f[i].equals(t[i])) return false;
    }
    return f.length == t.length;
  }

  private static int readRemaining(DataInputStream in) throws IOException {
    int multiplier = 1;
    int value = 0;
    int encoded;
    do {
      encoded = in.read();
      if (encoded < 0) throw new IOException("eof");
      value += (encoded & 127) * multiplier;
      multiplier *= 128;
    } while ((encoded & 128) != 0);
    return value;
  }

  private static void writeRemaining(OutputStream out, int length) throws IOException {
    do {
      int encoded = length % 128;
      length /= 128;
      if (length > 0) encoded |= 128;
      out.write(encoded);
    } while (length > 0);
  }
}
