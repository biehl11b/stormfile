package com.coastlinecode.stormfile;

/* StormFile: reads the words on a photo of a declarations page, on the phone (Google ML Kit, bundled model, works offline).
   Nothing is uploaded. Returns each line with its place on the page (0-1, from the top left) so StormFile can put table
   rows back together. Copyright (c) 2026 Coastline Code LLC. */

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Matrix;
import android.graphics.Rect;
import android.util.Base64;
import androidx.exifinterface.media.ExifInterface;
import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.google.mlkit.vision.common.InputImage;
import com.google.mlkit.vision.text.Text;
import com.google.mlkit.vision.text.TextRecognition;
import com.google.mlkit.vision.text.TextRecognizer;
import com.google.mlkit.vision.text.latin.TextRecognizerOptions;
import java.io.ByteArrayInputStream;

@CapacitorPlugin(name = "TextReader")
public class TextReaderPlugin extends Plugin {
    private TextRecognizer reader;

    @PluginMethod
    public void read(PluginCall call) {
        String data = call.getString("data");
        if (data == null || data.isEmpty()) { call.reject("No picture"); return; }
        Bitmap bmp;
        try {
            byte[] bytes = Base64.decode(data, Base64.DEFAULT);
            BitmapFactory.Options o = new BitmapFactory.Options();
            o.inJustDecodeBounds = true;
            BitmapFactory.decodeByteArray(bytes, 0, bytes.length, o);
            int side = Math.max(o.outWidth, o.outHeight), sample = 1;
            while (side / (sample * 2) >= 2400) sample *= 2; // keep memory low on older phones; 2400px is plenty for text
            BitmapFactory.Options o2 = new BitmapFactory.Options();
            o2.inSampleSize = sample;
            bmp = BitmapFactory.decodeByteArray(bytes, 0, bytes.length, o2);
            if (bmp == null) { call.reject("That picture couldn't be opened"); return; }
            int rot = 0;
            try {
                int or = new ExifInterface(new ByteArrayInputStream(bytes)).getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL);
                if (or == ExifInterface.ORIENTATION_ROTATE_90) rot = 90; else if (or == ExifInterface.ORIENTATION_ROTATE_180) rot = 180; else if (or == ExifInterface.ORIENTATION_ROTATE_270) rot = 270;
            } catch (Exception ignored) {}
            if (rot != 0) { Matrix m = new Matrix(); m.postRotate(rot); bmp = Bitmap.createBitmap(bmp, 0, 0, bmp.getWidth(), bmp.getHeight(), m, true); }
        } catch (Throwable e) { call.reject("That picture couldn't be opened"); return; }
        if (reader == null) reader = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS);
        final float w = bmp.getWidth(), h = bmp.getHeight();
        reader.process(InputImage.fromBitmap(bmp, 0))
            .addOnSuccessListener(text -> {
                JSArray lines = new JSArray();
                for (Text.TextBlock b : text.getTextBlocks()) {
                    for (Text.Line l : b.getLines()) {
                        Rect r = l.getBoundingBox();
                        JSObject x = new JSObject();
                        x.put("text", l.getText());
                        if (r != null) { x.put("x", r.left / w); x.put("y", r.top / h); x.put("w", r.width() / w); x.put("h", r.height() / h); }
                        // how much the line leans (rise over run on the page, 0-1 both ways): StormFile straightens the page with it
                        android.graphics.Point[] cp = l.getCornerPoints();
                        if (cp != null && cp.length == 4 && cp[1].x - cp[0].x > 0) x.put("s", ((cp[1].y - cp[0].y) / h) / ((cp[1].x - cp[0].x) / w));
                        lines.put(x);
                    }
                }
                JSObject out = new JSObject();
                out.put("text", text.getText());
                out.put("lines", lines);
                call.resolve(out);
            })
            .addOnFailureListener(e -> call.reject("The words on that picture couldn't be read"));
    }
}
