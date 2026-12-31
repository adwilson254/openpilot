package com.openrivian.broker;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.widget.TextView;

public class MainActivity extends Activity {
  @Override
  protected void onCreate(Bundle savedInstanceState) {
    super.onCreate(savedInstanceState);
    startForegroundService(new Intent(this, BrokerService.class));
    TextView view = new TextView(this);
    view.setText("OpenRivian MQTT broker is running on port 1883.");
    view.setTextSize(22);
    view.setPadding(48, 48, 48, 48);
    setContentView(view);
  }
}
