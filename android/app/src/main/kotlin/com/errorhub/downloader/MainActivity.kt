package com.errorhub.downloader

import android.accounts.AccountManager
import com.google.android.gms.auth.api.signin.GoogleSignIn
import com.google.android.gms.auth.api.signin.GoogleSignInOptions
import com.google.android.gms.common.api.ApiException
import android.app.Activity
import android.app.AlertDialog
import android.content.ClipboardManager
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.os.Environment
import android.provider.MediaStore
import android.webkit.JavascriptInterface
import android.webkit.ValueCallback
import android.webkit.URLUtil
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.io.File
import java.net.HttpURLConnection
import java.net.ServerSocket
import java.net.URL
import kotlin.concurrent.thread

class MainActivity : Activity() {

    companion object {
        private var port = 0          // the downloader server lives as long as the app process
        private var starting = false
    }

    private lateinit var web: WebView
    private var fileCb: ValueCallback<Array<Uri>>? = null
    private val reqFile = 4711
    private val reqAccount = 4712
    private val reqLogin = 4713
    private val reqGoogle = 4714
    private val prefs by lazy { getSharedPreferences("errorhub", Context.MODE_PRIVATE) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.setBackgroundDrawable(android.graphics.drawable.ColorDrawable(0xFF08020F.toInt()))   // dark from the first frame: no white screen
        web = WebView(this)
        web.setBackgroundColor(0xFF08020F.toInt())      // the WebView itself is white by default: make it dark
        setContentView(web)
        setupWebView()
        web.loadDataWithBaseURL(null, "<html><head><meta name='color-scheme' content='dark'><meta name='viewport' content='width=device-width,initial-scale=1'><style>html,body{margin:0;height:100%;background:#08020f}body{display:flex;flex-direction:column;align-items:center;justify-content:center;color:#cfc3ff;font:600 16px sans-serif;letter-spacing:.12em}.s{width:44px;height:44px;margin-bottom:18px;border-radius:50%;border:3px solid #2a2058;border-top-color:#5cc8ff;animation:r 1s linear infinite}@keyframes r{to{transform:rotate(360deg)}}</style></head><body><div class='s'></div>LOADING…</body></html>", "text/html", "utf-8", null)
        startServer()   // no Gmail account chooser at start any more
    }

    // ---- the app opens only after you pick a Google account that is on THIS phone (and, if a list is set, is on the allowed list) ----
    private fun allowedList(): List<String> = try {
        assets.open("allowed.txt").bufferedReader().readLines().map { it.trim().lowercase() }.filter { it.isNotEmpty() && !it.startsWith("#") }
    } catch (e: Exception) { emptyList() }

    private fun allowed(email: String): Boolean {
        val list = allowedList()
        return list.isEmpty() || list.contains(email.lowercase())
    }

    private fun askAccount() {
        try {
            val i = AccountManager.newChooseAccountIntent(null, null, arrayOf("com.google"), null, null, null, null)
            startActivityForResult(i, reqAccount)
        } catch (e: Exception) {
            AlertDialog.Builder(this).setMessage("No Google account found on this phone. Add one in Settings > Accounts, then open the app again.")
                .setCancelable(false).setPositiveButton("Close") { _, _ -> finish() }.show()
        }
    }

    private fun accountDenied(email: String?) {
        AlertDialog.Builder(this)
            .setTitle("Not allowed")
            .setMessage(if (email.isNullOrEmpty()) "Choose a Google account to open the app." else "$email is not on the allowed list of this app.")
            .setCancelable(false)
            .setPositiveButton("Choose again") { _, _ -> askAccount() }
            .setNegativeButton("Close") { _, _ -> finish() }
            .show()
    }

    private fun setupWebView() {
        val s = web.settings
        s.javaScriptEnabled = true
        s.domStorageEnabled = true
        s.databaseEnabled = true
        s.mediaPlaybackRequiresUserGesture = false
        s.allowFileAccess = false
        s.cacheMode = WebSettings.LOAD_DEFAULT
        web.addJavascriptInterface(Bridge(), "AndroidBridge")
        web.webViewClient = object : WebViewClient() {
            override fun onPageCommitVisible(view: WebView, url: String?) { view.setBackgroundColor(0xFF08020F.toInt()) }
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val u = request.url
                if (u.host == "127.0.0.1") return false
                try { startActivity(Intent(Intent.ACTION_VIEW, u)) } catch (e: Exception) { }   // Discord / Facebook open in the browser
                return true
            }
        }
        web.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(w: WebView, cb: ValueCallback<Array<Uri>>, params: FileChooserParams): Boolean {
                fileCb?.onReceiveValue(null)
                fileCb = cb
                return try {
                    startActivityForResult(params.createIntent(), reqFile)
                    true
                } catch (e: Exception) {
                    fileCb = null
                    false
                }
            }
        }
        web.isLongClickable = false
        web.setOnLongClickListener { true }          // no text selection on long press
        web.isHapticFeedbackEnabled = false
        web.setDownloadListener { url, _, contentDisposition, mime, _ -> saveToDownloads(url, contentDisposition, mime) }
    }

    @Deprecated("old API, still works")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == reqAccount) {
            val email = if (resultCode == RESULT_OK) data?.getStringExtra(AccountManager.KEY_ACCOUNT_NAME) else null
            if (!email.isNullOrEmpty() && allowed(email)) {
                prefs.edit().putString("account", email).apply()
                if (port == 0 && !starting) startServer() else web.reload()
            } else accountDenied(email)
            return
        }
        if (requestCode == reqGoogle) {
            var tok = ""
            var err = ""
            try {
                tok = GoogleSignIn.getSignedInAccountFromIntent(data).getResult(ApiException::class.java).idToken ?: ""
                if (tok.isEmpty()) err = "Google gave no token."
            } catch (e: ApiException) {
                err = if (e.statusCode == 12501) "Google sign-in was cancelled." else "Google sign-in failed (code " + e.statusCode + ")."
            } catch (e: Exception) { err = "Google sign-in failed." }
            web.evaluateJavascript("window.nativeGoogle&&window.nativeGoogle('" + tok + "','" + err + "')", null)
            return
        }
        if (requestCode == reqLogin) {
            web.evaluateJavascript("window.loginDone&&window.loginDone('" + (data?.getStringExtra("site") ?: "") + "'," + (resultCode == RESULT_OK) + ")", null)
            return
        }
        if (requestCode == reqFile) {
            fileCb?.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(resultCode, data))
            fileCb = null
        }
    }

    private inner class Bridge {
        @JavascriptInterface
        fun login(site: String) {
            runOnUiThread { startActivityForResult(Intent(this@MainActivity, LoginActivity::class.java).putExtra("site", site), reqLogin) }
        }

        @JavascriptInterface
        fun googleSignIn(webClientId: String) {
            runOnUiThread {
                try {
                    val opts = GoogleSignInOptions.Builder(GoogleSignInOptions.DEFAULT_SIGN_IN).requestIdToken(webClientId).requestEmail().build()
                    val client = GoogleSignIn.getClient(this@MainActivity, opts)
                    client.signOut().addOnCompleteListener { startActivityForResult(client.signInIntent, reqGoogle) }   // signOut first = the account list always shows
                } catch (e: Exception) {
                    web.evaluateJavascript("window.nativeGoogle&&window.nativeGoogle('','Google sign-in could not start.')", null)
                }
            }
        }

        @JavascriptInterface
        fun account(): String = prefs.getString("account", "") ?: ""

        @JavascriptInterface
        fun switchAccount() {
            runOnUiThread { askAccount() }
        }

        @JavascriptInterface
        fun paste(): String {
            return try {
                val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                cm.primaryClip?.getItemAt(0)?.coerceToText(this@MainActivity)?.toString() ?: ""
            } catch (e: Exception) { "" }
        }
    }

    private fun startServer() {
        if (port == 0 && !starting) {
            starting = true
            val p = try { ServerSocket(47821).use { it.localPort } } catch (e: Exception) { ServerSocket(0).use { it.localPort } }
            val staticDir = File(filesDir, "static")
            thread {
                try {
                    if (!Python.isStarted()) Python.start(AndroidPlatform(applicationContext))   // first start unpacks Python: do it off the UI thread
                    staticDir.deleteRecursively()
                    copyAssets("static", staticDir)
                    Python.getInstance().getModule("android_main").callAttr(
                        "start", p, File(cacheDir, "vcache").absolutePath, staticDir.absolutePath, filesDir.absolutePath,
                        applicationInfo.nativeLibraryDir)
                    port = p
                } catch (e: Exception) {
                    runOnUiThread { Toast.makeText(this, "Could not start: " + e.message, Toast.LENGTH_LONG).show() }
                }
            }
        }
        thread {
            var tries = 0
            while (tries++ < 150) {                       // wait up to ~45 s for the server
                if (port != 0) {
                    try {
                        val c = URL("http://127.0.0.1:$port/health").openConnection() as HttpURLConnection
                        c.connectTimeout = 500; c.readTimeout = 1000
                        if (c.responseCode == 200) {
                            runOnUiThread { web.loadUrl("http://127.0.0.1:$port/") }
                            return@thread
                        }
                    } catch (e: Exception) { }
                }
                Thread.sleep(300)
            }
            runOnUiThread { Toast.makeText(this, "The downloader did not start. Close the app and open it again.", Toast.LENGTH_LONG).show() }
        }
    }

    private fun copyAssets(from: String, to: File) {
        val list = assets.list(from) ?: return
        if (list.isEmpty()) {                              // a file
            to.parentFile?.mkdirs()
            assets.open(from).use { i -> to.outputStream().use { o -> i.copyTo(o) } }
        } else {
            to.mkdirs()
            for (name in list) copyAssets("$from/$name", File(to, name))
        }
    }

    /** the real title of the video (also Bengali / Hindi / emoji ...): read the UTF-8 name the server sends */
    private fun fileNameFrom(cd: String?, url: String, mime: String?): String {
        if (!cd.isNullOrEmpty()) {
            val m = Regex("filename\\*\\s*=\\s*([^']*)''([^;]+)", RegexOption.IGNORE_CASE).find(cd)
            if (m != null) {
                try {
                    val charset = m.groupValues[1].ifEmpty { "UTF-8" }
                    val n = java.net.URLDecoder.decode(m.groupValues[2].trim().replace("+", "%2B"), charset)
                    if (n.isNotBlank()) return n.replace('/', '_')
                } catch (e: Exception) { }
            }
        }
        return URLUtil.guessFileName(url, cd, mime)
    }

    private fun saveToDownloads(url: String, contentDisposition: String?, mime: String?) {
        thread {
            try {
                val conn = URL(url).openConnection() as HttpURLConnection
                val type = mime ?: conn.contentType ?: "video/mp4"
                val name = fileNameFrom(contentDisposition ?: conn.getHeaderField("Content-Disposition"), url, type)
                val values = ContentValues().apply {
                    put(MediaStore.Downloads.DISPLAY_NAME, name)
                    put(MediaStore.Downloads.MIME_TYPE, type)
                    put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS)
                }
                val uri = contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
                    ?: throw Exception("cannot create file")
                runOnUiThread { Toast.makeText(this, "Saving $name …", Toast.LENGTH_SHORT).show() }
                conn.inputStream.use { i -> contentResolver.openOutputStream(uri)!!.use { o -> i.copyTo(o) } }
                runOnUiThread { Toast.makeText(this, "Saved in Downloads: $name", Toast.LENGTH_LONG).show() }
            } catch (e: Exception) {
                runOnUiThread { Toast.makeText(this, "Save failed: " + e.message, Toast.LENGTH_LONG).show() }
            }
        }
    }

    @Deprecated("old API, still works")
    override fun onBackPressed() {
        if (web.canGoBack()) web.goBack() else super.onBackPressed()
    }
}
