package com.grocerypos.app;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.res.AssetManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.print.PrintAttributes;
import android.os.CancellationSignal;
import android.os.ParcelFileDescriptor;
import android.print.PageRange;
import android.print.PrintDocumentAdapter;
import android.print.PrintManager;
import android.view.KeyEvent;
import android.view.View;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.LinearLayout;
import android.widget.TextView;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

/**
 * The one screen of the app.
 *
 * The software itself is unchanged: the same Python that serves the counter PC
 * is started here on a background thread, and the same screens are shown in a
 * web view pointed at the phone's own address. Nothing leaves the phone.
 */
public class MainActivity extends Activity {

    /** Where the screens are unpacked to, inside the app's private folder. */
    private static final String WEB_FOLDER = "frontend";

    private WebView web;
    private LinearLayout splash;
    private TextView splashText;
    private final Handler ui = new Handler(Looper.getMainLooper());

    /** The phone's own address the software answers on. */
    private String shopAddress = "";

    /** Held only while a slip is being printed, so it is not collected early. */
    private WebView slip;

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        setContentView(R.layout.activity_main);

        web = findViewById(R.id.web);
        splash = findViewById(R.id.splash);
        splashText = findViewById(R.id.splash_text);

        // A till should not go dark while the shopkeeper is serving someone.
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);

        prepareWebView();

        // Starting the software touches the disk and builds the shop book on
        // a first run, so it is done off the screen thread.
        new Thread(this::startSoftware, "pos-start").start();
    }

    // -----------------------------------------------------------------------
    // Starting the software
    // -----------------------------------------------------------------------

    private void startSoftware() {
        try {
            File webDir = new File(getFilesDir(), WEB_FOLDER);
            unpackScreens(webDir);

            if (!Python.isStarted()) {
                Python.start(new AndroidPlatform(this));
            }
            Python py = Python.getInstance();
            PyObject entry = py.getModule("backend.android_entry");

            File dataDir = new File(getFilesDir(), "shopdata");
            PyObject result = entry.callAttr(
                    "start", dataDir.getAbsolutePath(), webDir.getAbsolutePath(), 8000);
            String url = result == null ? "" : result.toString();

            if (url.isEmpty()) {
                String why = entry.callAttr("last_error").toString();
                showFailure(why.isEmpty() ? "The software could not start." : why);
                return;
            }
            shopAddress = url;
            ui.post(() -> web.loadUrl(url));
        } catch (Throwable problem) {
            showFailure(describe(problem));
        }
    }

    /**
     * Copy the screens out of the app into a folder the software can read.
     *
     * They are packed into the app read-only, and only unpacked again when the
     * app has been updated, so an ordinary start stays quick.
     */
    private void unpackScreens(File target) throws IOException {
        File stamp = new File(target, ".version");
        String current = versionStamp();
        if (stamp.isFile() && current.equals(readAll(stamp))) {
            return;
        }
        deleteTree(target);
        copyAssetFolder(getAssets(), WEB_FOLDER, target);
        try (OutputStream out = new FileOutputStream(stamp)) {
            out.write(current.getBytes("UTF-8"));
        }
    }

    /**
     * What tells one build of the app from another.
     *
     * The time the app was last installed is part of it, not only its version
     * number. Two builds can carry the same number - they do all through a
     * day's work on the software - and without this the phone would keep
     * showing the screens it unpacked the first time, however many times the
     * app was replaced.
     */
    private String versionStamp() {
        try {
            android.content.pm.PackageInfo info =
                    getPackageManager().getPackageInfo(getPackageName(), 0);
            return info.versionName + "-" + longVersionCode()
                    + "-" + info.lastUpdateTime;
        } catch (Exception ignored) {
            return String.valueOf(System.currentTimeMillis());
        }
    }

    @SuppressWarnings("deprecation")
    private long longVersionCode() throws Exception {
        android.content.pm.PackageInfo info =
                getPackageManager().getPackageInfo(getPackageName(), 0);
        return Build.VERSION.SDK_INT >= Build.VERSION_CODES.P
                ? info.getLongVersionCode() : info.versionCode;
    }

    private static void copyAssetFolder(AssetManager assets, String from, File to)
            throws IOException {
        String[] names = assets.list(from);
        if (names == null || names.length == 0) {       // a file, not a folder
            File parent = to.getParentFile();
            if (parent != null && !parent.isDirectory() && !parent.mkdirs()) {
                throw new IOException("Could not make " + parent);
            }
            try (InputStream in = assets.open(from);
                 OutputStream out = new FileOutputStream(to)) {
                byte[] buffer = new byte[16384];
                int read;
                while ((read = in.read(buffer)) > 0) {
                    out.write(buffer, 0, read);
                }
            }
            return;
        }
        if (!to.isDirectory() && !to.mkdirs()) {
            throw new IOException("Could not make " + to);
        }
        for (String name : names) {
            copyAssetFolder(assets, from + "/" + name, new File(to, name));
        }
    }

    private static void deleteTree(File path) {
        File[] children = path.listFiles();
        if (children != null) {
            for (File child : children) {
                deleteTree(child);
            }
        }
        // Nothing to do if it was not there in the first place.
        //noinspection ResultOfMethodCallIgnored
        path.delete();
    }

    private static String readAll(File file) {
        try (InputStream in = new java.io.FileInputStream(file)) {
            java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
            byte[] buffer = new byte[4096];
            int read;
            while ((read = in.read(buffer)) > 0) {
                out.write(buffer, 0, read);
            }
            return out.toString("UTF-8");
        } catch (IOException problem) {
            return "";
        }
    }

    // -----------------------------------------------------------------------
    // The screen
    // -----------------------------------------------------------------------

    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    private void prepareWebView() {
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);          // the sign-in is kept here
        s.setDatabaseEnabled(true);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setBuiltInZoomControls(false);
        s.setDisplayZoomControls(false);
        s.setSupportZoom(false);
        s.setTextZoom(100);                    // ignore a huge system font size
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);
        s.setMediaPlaybackRequiresUserGesture(false);

        web.setWebChromeClient(new WebChromeClient());
        web.addJavascriptInterface(new Bridge(), "AndroidPOS");

        web.setWebViewClient(new WebViewClient() {
            @Override
            public void onPageFinished(WebView view, String url) {
                // A web view has no print of its own, so send it to Android's
                // printing, which reaches a Bluetooth or Wi-Fi till printer and
                // can also save the receipt as a PDF.
                view.evaluateJavascript(
                        "window.print=function(){AndroidPOS.printPage();};", null);
                showScreen();
            }
        });
    }

    private void showScreen() {
        ui.post(() -> {
            splash.setVisibility(View.GONE);
            web.setVisibility(View.VISIBLE);
        });
    }

    private void showFailure(String message) {
        ui.post(() -> {
            splash.setVisibility(View.VISIBLE);
            web.setVisibility(View.GONE);
            splashText.setText(message);
        });
    }

    private static String describe(Throwable problem) {
        String text = problem.getMessage();
        return "The software could not start.\n\n"
                + problem.getClass().getSimpleName()
                + (text == null ? "" : ": " + text);
    }

    /** What the screens may ask the phone to do. Printing, and nothing else. */
    private class Bridge {
        @JavascriptInterface
        public void printPage() {
            ui.post(MainActivity.this::printReceipt);
        }

        /**
         * Print a slip on its own. The screen sends the slip's own markup and
         * it is printed from a page that holds nothing else, so none of the
         * software's own layout can reach the paper.
         */
        @JavascriptInterface
        public void printDocument(String html) {
            ui.post(() -> printSlip(html));
        }
    }

    private void printSlip(String html) {
        final WebView page = new WebView(this);
        page.getSettings().setJavaScriptEnabled(false);
        slip = page;
        page.setWebViewClient(new WebViewClient() {
            @Override
            public void onPageFinished(WebView view, String url) {
                send(view, "Grocery POS");
            }
        });
        String doc = "<!DOCTYPE html><html><head><meta charset=\"utf-8\">"
                + "<link rel=\"stylesheet\" href=\"/css/print.css\"></head>"
                + "<body><div id=\"print-root\" class=\"print-root\">"
                + html + "</div></body></html>";
        page.loadDataWithBaseURL(shopAddress, doc, "text/html", "UTF-8", null);
    }

    private void printReceipt() {
        send(web, "Grocery POS");
    }

    private void send(WebView from, String jobName) {
        PrintManager printer = (PrintManager) getSystemService(PRINT_SERVICE);
        if (printer == null) {
            slip = null;
            return;
        }
        // The page keeps the slip on screen until it hears that the paper has
        // been drawn. Android only draws it when a printer is picked, which is
        // long after the sale is done, so the adapter is wrapped to pass that
        // moment back. Without this the slip would be cleared first and the
        // page would come out blank.
        final PrintDocumentAdapter inner = from.createPrintDocumentAdapter(jobName);
        PrintDocumentAdapter adapter = new PrintDocumentAdapter() {
            @Override
            public void onStart() {
                inner.onStart();
            }

            @Override
            public void onLayout(PrintAttributes was, PrintAttributes now,
                                 CancellationSignal cancel,
                                 LayoutResultCallback done, Bundle extras) {
                inner.onLayout(was, now, cancel, done, extras);
            }

            @Override
            public void onWrite(PageRange[] pages, ParcelFileDescriptor out,
                                CancellationSignal cancel, WriteResultCallback done) {
                inner.onWrite(pages, out, cancel, done);
            }

            @Override
            public void onFinish() {
                inner.onFinish();
                ui.post(() -> {
                    slip = null;
                    web.evaluateJavascript(
                            "window.__posPrintDone && window.__posPrintDone();", null);
                });
            }
        };
        printer.print(jobName, adapter,
                new PrintAttributes.Builder()
                        .setMediaSize(PrintAttributes.MediaSize.ISO_A4)
                        .build());
    }

    // -----------------------------------------------------------------------
    // The phone's back button
    // -----------------------------------------------------------------------

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (keyCode == KeyEvent.KEYCODE_BACK && web.canGoBack()) {
            web.goBack();
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }
}
