package com.cognitav.studio;
import android.app.*;
import android.os.*;
import android.content.*;
import android.graphics.*;
import android.net.Uri;
import android.view.*;
import android.widget.*;
import java.net.*;
import java.io.*;
import org.json.*;

public class Studio extends Activity {
    static final String REPO="mehmetdem2005/Cognitav-2.0", WEB="https://github.com/"+REPO;
    static final int BG=0xff101522, LIGHT=0xffedf5ff, MUTED=0xffa9b9cf, ACCENT=0xff74e6c6;
    LinearLayout box, results;
    EditText task;
    CheckBox actor;
    RadioGroup modes;
    int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    TextView line(LinearLayout p,String s,int size,int color){
        TextView v=new TextView(this);v.setText(s);v.setTextColor(color);v.setTextSize(size);
        v.setPadding(0,dp(8),0,dp(6));p.addView(v);return v;
    }
    void button(LinearLayout p,String s,boolean primary,View.OnClickListener click){
        Button v=new Button(this);v.setText(s);v.setAllCaps(false);v.setTextColor(primary?BG:LIGHT);
        v.setBackgroundTintList(android.content.res.ColorStateList.valueOf(primary?ACCENT:0xff28364e));
        v.setOnClickListener(click);p.addView(v,-1,-2);
    }
    void open(String url){
        try{startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(url)));}
        catch(ActivityNotFoundException e){Toast.makeText(this,"Tarayıcı bulunamadı",Toast.LENGTH_LONG).show();}
    }
    public void onCreate(Bundle state){
        super.onCreate(state);getWindow().setStatusBarColor(BG);
        ScrollView scroll=new ScrollView(this);scroll.setBackgroundColor(BG);
        box=new LinearLayout(this);box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(20),dp(18),dp(20),dp(32));scroll.addView(box);setContentView(scroll);
        line(box,"COGNITAV    /    STUDIO",15,ACCENT);
        line(box,"Yeni sahne",30,LIGHT);
        line(box,"DeepSeek  •  Blender 4.2",15,MUTED);
        modes=new RadioGroup(this);modes.setOrientation(LinearLayout.HORIZONTAL);box.addView(modes);
        for(String name:new String[]{"Video","Görsel","GLB"}){
            RadioButton r=new RadioButton(this);r.setId(View.generateViewId());r.setText(name);modes.addView(r);
        }
        modes.check(modes.getChildAt(0).getId());
        task=new EditText(this);task.setHint("Sahneyi, hareketi ve ışığı tarif et…");task.setMinLines(4);
        task.setGravity(Gravity.TOP);task.setText(getPreferences(0).getString("draft",""));box.addView(task);
        actor=new CheckBox(this);actor.setText("Ada Fethi  •  yalnızca kayıtlı model");box.addView(actor);
        line(box,"Komut panoya kopyalanır. GitHub'da yoruma yapıştırıp gönder. Yorum herkese açık olur ve işlem API kredisi kullanabilir. Özel bilgi ekleme.",14,MUTED);
        button(box,"Komutu kopyala ve GitHub’ı aç",true,v->{
            String t=task.getText().toString().trim();
            if(t.isEmpty()){task.setError("Sahneyi tarif et");return;}
            int i=modes.indexOfChild(modes.findViewById(modes.getCheckedRadioButtonId()));
            if(actor.isChecked()&&i==2){Toast.makeText(this,"Karakter için Video veya Görsel seç",Toast.LENGTH_LONG).show();return;}
            String cmd="/render "+(actor.isChecked()?"[ada-fethi] ":"")+new String[]{"video ","görsel ","game-ready asset "}[i]+t;
            ((ClipboardManager)getSystemService(CLIPBOARD_SERVICE)).setPrimaryClip(ClipData.newPlainText("Cognitav",cmd));
            open(WEB+"/issues/1#new_comment_field");
        });
        line(box,"Son çalışmalar",22,LIGHT);
        line(box,"Çıktılar için çalışmayı açıp Artifacts bölümüne git. İndirmek için GitHub oturumu gerekebilir.",14,MUTED);
        button(box,"Durumu yenile",false,v->refresh());
        results=new LinearLayout(this);results.setOrientation(LinearLayout.VERTICAL);box.addView(results);
        button(box,"Tüm çalışmalar",false,v->open(WEB+"/actions/workflows/blender-ai-loop.yml"));
        refresh();
    }
    protected void onPause(){getPreferences(0).edit().putString("draft",task.getText().toString()).apply();super.onPause();}
    void refresh(){
        results.removeAllViews();line(results,"Kontrol ediliyor…",14,MUTED);
        new Thread(()->{
            try{
                HttpURLConnection c=(HttpURLConnection)new URL("https://api.github.com/repos/"+REPO+"/actions/workflows/blender-ai-loop.yml/runs?per_page=5").openConnection();
                c.setConnectTimeout(10000);c.setReadTimeout(12000);c.setRequestProperty("User-Agent","CognitavStudio");
                StringBuilder s=new StringBuilder();
                try(BufferedReader in=new BufferedReader(new InputStreamReader(c.getInputStream(),"UTF-8"))){
                    String l;while((l=in.readLine())!=null)s.append(l);
                }finally{c.disconnect();}
                JSONArray list=new JSONObject(s.toString()).getJSONArray("workflow_runs");
                runOnUiThread(()->{
                    results.removeAllViews();
                    for(int i=0;i<list.length();i++){
                        JSONObject j=list.optJSONObject(i);if(j==null)continue;
                        long id=j.optLong("id");String status=j.isNull("conclusion")?j.optString("status"):j.optString("conclusion");
                        button(results,"#"+j.optInt("run_number")+"   ·   "+status,false,v->open(WEB+"/actions/runs/"+id));
                    }
                    if(list.length()==0)line(results,"Henüz çalışma yok.",14,MUTED);
                });
            }catch(Exception e){runOnUiThread(()->{results.removeAllViews();line(results,"Liste alınamadı. GitHub üzerinden kontrol edebilirsin.",14,MUTED);});}
        }).start();
    }
}
