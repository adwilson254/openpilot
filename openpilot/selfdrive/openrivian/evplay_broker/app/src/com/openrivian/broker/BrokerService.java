package com.openrivian.broker;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.Service;
import android.content.Intent;
import android.os.IBinder;

public class BrokerService extends Service {
  static final int PORT = 1883;
  private MqttBroker broker;

  @Override
  public int onStartCommand(Intent intent, int flags, int startId) {
    NotificationChannel channel = new NotificationChannel("broker", "MQTT broker", NotificationManager.IMPORTANCE_LOW);
    getSystemService(NotificationManager.class).createNotificationChannel(channel);
    Notification notification = new Notification.Builder(this, "broker")
        .setContentTitle("OpenRivian broker")
        .setContentText("Listening on port " + PORT)
        .setSmallIcon(android.R.drawable.stat_sys_upload)
        .build();
    startForeground(1, notification);
    if (broker == null) {
      broker = new MqttBroker(PORT);
      try {
        broker.start();
      } catch (Exception e) {
        stopSelf();
      }
    }
    return START_STICKY;
  }

  @Override
  public void onDestroy() {
    if (broker != null) broker.stop();
    super.onDestroy();
  }

  @Override
  public IBinder onBind(Intent intent) {
    return null;
  }
}
