package app.pippilot;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.text.InputType;
import android.view.Menu;
import android.view.MenuItem;
import android.webkit.HttpAuthHandler;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.EditText;
import android.widget.LinearLayout;

/** Thin shell: shows the PipPilot dashboard that runs on your computer/server. */
public class MainActivity extends Activity {
    private WebView web;
    private SharedPreferences prefs;
    private int authTries = 0;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = getSharedPreferences("pippilot", MODE_PRIVATE);
        web = new WebView(this);
        setContentView(web);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);

        web.setWebViewClient(new WebViewClient() {
            @Override
            public void onReceivedHttpAuthRequest(WebView view, HttpAuthHandler handler, String host, String realm) {
                if (authTries++ >= 2) {          // wrong password: stop the retry loop and ask again
                    handler.cancel();
                    askServer();
                    return;
                }
                handler.proceed("pippilot", prefs.getString("pw", ""));
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                authTries = 0;
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request.isForMainFrame()) {
                    view.loadData("<html><body style='font-family:sans-serif;padding:24px'>"
                            + "<h3>Can't reach PipPilot</h3>"
                            + "<p>Is it running on your computer or server? Is your phone on the same Wi-Fi (or VPN)?</p>"
                            + "<p>Menu &rarr; Change server to fix the address or password.</p></body></html>",
                            "text/html", "UTF-8");
                }
            }
        });

        String url = prefs.getString("url", "");
        if (url.isEmpty()) {
            askServer();
        } else {
            web.loadUrl(url);
        }
    }

    private void askServer() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad = (int) (20 * getResources().getDisplayMetrics().density);
        box.setPadding(pad, pad / 2, pad, 0);

        final EditText url = new EditText(this);
        url.setHint("http://192.168.1.5:5055");
        url.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        url.setText(prefs.getString("url", ""));
        box.addView(url);

        final EditText pw = new EditText(this);
        pw.setHint("Password");
        pw.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        pw.setText(prefs.getString("pw", ""));
        box.addView(pw);

        new AlertDialog.Builder(this)
                .setTitle("PipPilot server")
                .setMessage("Address shown by start_phone on your computer, and the password you chose.")
                .setView(box)
                .setCancelable(false)
                .setPositiveButton("Connect", (d, w) -> {
                    String u = url.getText().toString().trim();
                    if (!u.startsWith("http://") && !u.startsWith("https://")) {
                        u = "http://" + u;
                    }
                    prefs.edit().putString("url", u).putString("pw", pw.getText().toString()).apply();
                    authTries = 0;
                    web.loadUrl(u);
                })
                .show();
    }

    @Override
    public boolean onCreateOptionsMenu(Menu menu) {
        menu.add(0, 1, 0, "Reload");
        menu.add(0, 2, 1, "Change server");
        return true;
    }

    @Override
    public boolean onOptionsItemSelected(MenuItem item) {
        if (item.getItemId() == 1) {
            authTries = 0;
            String u = prefs.getString("url", "");
            if (!u.isEmpty()) web.loadUrl(u);
            return true;
        }
        if (item.getItemId() == 2) {
            askServer();
            return true;
        }
        return super.onOptionsItemSelected(item);
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) {
            web.goBack();
        } else {
            super.onBackPressed();
        }
    }
}
