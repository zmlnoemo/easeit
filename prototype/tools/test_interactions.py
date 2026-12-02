#!/usr/bin/env python3
"""交互链路回归测试：用 headless Chrome 真实点击，验证 PRD 关键交互。

覆盖:
  P1  关系单选 → 实战辅助需先选关系
  P1a 示例填充 → 场景标识实时预览 → 必填校验 → 开始训练
  P2  双开关联动（4 种组合）→ 计时器累加 → 发送消息 → 打字机回复
  P3  报告提示可信度标记 → 雷达图折叠 → CTA
  P5  逐句标注 → 点句弹层 → 时间轴定位
  P6  针对练习达标移除 → 庆祝

用法: python3 tools/test_interactions.py
"""
import json
import os
import subprocess
import sys

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
HERE = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.normpath(os.path.join(HERE, "..", "screens", "generated"))
APP = os.path.join(GEN, "app.html")

HARNESS = r"""
<script>
window.__T__ = { log: [], fail: [], done: [] };
function ok(name, cond, detail) {
  if (cond) window.__T__.done.push(name);
  else window.__T__.fail.push(name + (detail ? ' :: ' + detail : ''));
}
function q(sel){ return document.querySelector(sel); }
function qa(sel){ return Array.from(document.querySelectorAll(sel)); }
function txt(sel){ var e=q(sel); return e ? (e.textContent||'').trim() : null; }

(async function(){
  try{
    var S = window.EaseitStore, U = window.EaseitUI;
    function sleep(ms){ return new Promise(function(r){setTimeout(r,ms);}); }
    // 等待 ui.js 的 boot() 完成（DOMContentLoaded 后）
    for (var i=0; i<50 && document.querySelectorAll('.ix').length < 4; i++) await sleep(20);
    await sleep(60);
    ok('boot 完成，交互层已注入', document.querySelectorAll('.ix').length >= 4,
       'ix=' + document.querySelectorAll('.ix').length);

    // ---------- P1 关系单选 ----------
    var hit = q('#p_home .ix-relhit');
    ok('P1 关系热区存在', !!hit);
    if (hit) {
      hit.click();
      ok('P1 关系写入状态', S.state.scene.relation === '朋友', S.state.scene.relation);
      ok('P1 选中态 applied', hit.classList.contains('on'));
    }

    // ---------- P1 实战辅助需先选关系 ----------
    S.setScene({relation:''});
    var liveHot = qa('#p_home .hot').find(function(h){return h.dataset.go==='live_select';});
    ok('P1 实战热区存在', !!liveHot);
    if (liveHot) {
      liveHot.click();
      ok('P1 未选关系时拦截实战', q('#p_live_select').classList.contains('on') === false);
    }
    S.setScene({relation:'朋友'});
    if (liveHot) {
      liveHot.click();
      ok('P1 已选关系可进入实战', q('#p_live_select').classList.contains('on'));
    }

    // ---------- P1a 四要素 ----------
    U.go('custom_select2');
    await sleep(60);
    var examples = qa('#p_custom_select2 .ix-example');
    ok('P1a 示例按钮存在', examples.length === 3, 'count=' + examples.length);
    examples.forEach(function(b){ b.click(); });
    await sleep(30);
    ok('P1a 三要素已填', !!S.state.scene.traits && !!S.state.scene.topic && !!S.state.scene.purpose);
    ok('P1a 场景标识已生成', /-/.test(S.state.sceneName), S.state.sceneName);
    ok('P1a 预览文案同步', txt('#ixSceneName') === S.state.sceneName);

    var ta = q('#p_custom_select2 .ix-field[data-f="traits"] .ix-input');
    ta.value = ''; ta.dispatchEvent(new Event('input'));
    var btn = q('#ixStartBtn');
    ok('P1a 按钮置灰态', btn.classList.contains('disabled'));
    btn.click();
    ok('P1a 缺项时拦截', q('#p_practice').classList.contains('on') === false);
    ta.value = S.EXAMPLES.traits; ta.dispatchEvent(new Event('input'));
    btn.click();
    await sleep(60);
    ok('P1a 完整后可进入训练', q('#p_practice').classList.contains('on'));

    // ---------- P2 双开关联动 ----------
    var sem = q('#p_practice .ix-toggle-hit[data-kind="semantic"]');
    var con = q('#p_practice .ix-toggle-hit[data-kind="content"]');
    ok('P2 双开关存在', !!sem && !!con);
    var panel = q('#p_practice .ix-guide-panel');
    var colC = q('#p_practice .ix-guide-col[data-col="content"]');
    var colS = q('#p_practice .ix-guide-col[data-col="semantic"]');

    ok('P2 全关时面板隐藏', panel.classList.contains('hidden'));
    sem.click(); await sleep(20);
    ok('P2 仅语义开→语义栏显示', !colS.classList.contains('hidden') && colC.classList.contains('hidden'));
    con.click(); await sleep(20);
    ok('P2 双开→两栏显示', !colS.classList.contains('hidden') && !colC.classList.contains('hidden'));
    sem.click(); await sleep(20);
    ok('P2 仅内容开→内容栏显示', !colC.classList.contains('hidden') && colS.classList.contains('hidden'));
    con.click(); await sleep(20);
    ok('P2 全关→面板隐藏', panel.classList.contains('hidden'));

    var before = S.state.hintSeconds;
    sem.click();
    await sleep(1300);
    ok('P2 计时器累加', S.state.hintSeconds > before, before + '->' + S.state.hintSeconds);
    ok('P2 计时器文本同步', txt('#ixTimer_practice').indexOf(S.fmtTime(S.state.hintSeconds)) >= 0,
       txt('#ixTimer_practice') + ' vs ' + S.fmtTime(S.state.hintSeconds));
    sem.click();

    var input = q('#ixInput_practice');
    var send = q('#ixSend_practice');
    input.value = '美玲姐，你和姐夫真是太登对了';
    send.click();
    ok('P2 发送后进入等待态', send.disabled === true);
    await sleep(2500);
    ok('P2 对方已回复', S.state.dialogue.length >= 2, 'len=' + S.state.dialogue.length);
    ok('P2 回复后按钮恢复', send.disabled === false);
    ok('P2 气泡已渲染', qa('#ixDlg_practice .ix-bubble').length >= 2);

    // 保持一项提示开启，用于验证报告页的可信度标记
    sem.click();
    await sleep(30);

    // ---------- P3 报告 ----------
    var endHot = qa('#p_practice .hot').find(function(h){return h.dataset.go==='settlement';});
    endHot.click();
    await sleep(100);
    ok('P3 已进入报告页', q('#p_report').classList.contains('on'));
    ok('P3 提示可信度标记出现', q('#ixConf') && !q('#ixConf').hidden);
    ok('P3 建议文案存在', (txt('#ixAdvice')||'').indexOf('个人化') >= 0);
    var rt = q('#ixRadarToggle');
    ok('P3 雷达图默认折叠', q('#ixRadar').hidden === true);
    rt.click(); await sleep(20);
    ok('P3 雷达图可展开', q('#ixRadar').hidden === false);
    ok('P3 雷达图5维度', qa('#ixRadar .ix-radar-row').length === 5);
    rt.click(); await sleep(20);
    ok('P3 雷达图可收起', q('#ixRadar').hidden === true);

    // ---------- P5 复盘 ----------
    q('#ixToReview').click();
    await sleep(100);
    var utags = qa('#p_review_suggest1 .ix-utag');
    ok('P5 逐句标注已生成', utags.length >= 3, 'count=' + utags.length);
    ok('P5 标注含三态', qa('#p_review_suggest1 .ix-utag.good').length > 0 &&
                       qa('#p_review_suggest1 .ix-utag.warn').length > 0);
    utags[1].click(); await sleep(30);
    ok('P5 句子详情弹层打开', q('#ixSheet').hidden === false);
    ok('P5 弹层有内容', (txt('#ixSheetBody')||'').length > 10);
    q('#ixSheetX').click(); await sleep(20);
    ok('P5 弹层可关闭', q('#ixSheet').hidden === true);
    var play = q('#ixPlay');
    ok('P5 播放按钮存在', !!play);
    play.click(); await sleep(1200);
    ok('P5 时间轴前进', Number(q('#ixTc').dataset.t) > 0, q('#ixTc').dataset.t);
    play.click();

    // ---------- P6 针对练习 ----------
    var t2 = qa('#p_review_suggest1 .hot').find(function(h){return h.dataset.go==='transfer';});
    t2.click();
    await sleep(100);
    ok('P6 已进入针对练习', q('#p_transfer').classList.contains('on'));
    var fxs = qa('#p_transfer .ix-fx');
    ok('P6 聚焦句列表存在', fxs.length >= 1, 'count=' + fxs.length);
    if (fxs.length) {
      fxs[0].click(); await sleep(40);
      ok('P6 达标后标记 done', qa('#p_transfer .ix-fx.done').length === 1);
    }
    qa('#p_transfer .ix-fx:not(.done)').forEach(function(n){ n.click(); });
    await sleep(60);
    ok('P6 全部达标显示庆祝', q('#ixMastered') && q('#ixMastered').hidden === false);

    // ---------- PRD 补齐项校验 ----------
    // F2.7 副作用提示常驻且文案固定
    var sf = q('#p_practice .ix-sidefx');
    ok('F2.7 副作用提示存在', !!sf);
    ok('F2.7 文案固定', sf && sf.textContent.trim() === '开启内容/语义提示会影响总评分数', sf && sf.textContent.trim());
    ok('F2.7 副作用提示不可关闭', sf && !sf.querySelector('button') && !sf.onclick);
    var sf2 = q('#p_transfer .ix-sidefx');
    ok('F2.7 实战训练页同样常驻', !!sf2);

    // F5 情绪可视化：训练页 + 复盘页 + 报告页
    ok('F5 情绪元数据存在', !!(S.MOOD && S.MOOD.proud && S.MOOD.proud.emoji));
    var peerBubbles = qa('#ixDlg_practice .ix-bubble.peer');
    ok('F5 训练页气泡带情绪表情', peerBubbles.length > 0 &&
       !!peerBubbles[0].querySelector('.ix-mood'));
    ok('F5 情绪有 aria 标签', peerBubbles.length > 0 &&
       (peerBubbles[0].querySelector('.ix-mood').getAttribute('aria-label')||'').indexOf('情绪') >= 0);
    var inlineMoods = qa('#p_review_suggest1 .ix-mood-inline');
    ok('F5 复盘页逐句情绪特效', inlineMoods.length >= 2, 'count=' + inlineMoods.length);
    var moodTrack = q('#ixMoodTrack');
    ok('F5 报告页情绪轨迹', moodTrack && moodTrack.querySelectorAll('.ix-mood-step').length >= 2);

    // F3.2 评分曲线（通过「成长趋势 / 维度雷达」切换展示，与 Figma 雷达图共用区域）
    U.go('records'); await sleep(100);
    var curve = q('#ixCurve');
    ok('F3.2 评分曲线容器存在', !!curve);
    ok('F3.2 默认展示雷达图', curve && curve.hidden === true);
    var vt = q('#ixViewToggle');
    ok('F3.2 评分视图切换存在', !!vt);
    ok('F3.2 切换含雷达/趋势两个视图', vt && vt.querySelectorAll('button[data-v]').length === 2);
    vt.querySelector('[data-v=curve]').click(); await sleep(60);
    ok('F3.2 可切换到成长趋势', curve.hidden === false);
    ok('F3.2 曲线为折线图', curve && !!curve.querySelector('polyline'));
    ok('F3.2 曲线有数据点', curve && curve.querySelectorAll('circle').length >= 2);
    var beforeFilter = curve.querySelectorAll('circle').length;
    // 切回雷达视图
    vt.querySelector('[data-v=radar]').click(); await sleep(40);
    ok('F3.2 可切回维度雷达', curve.hidden === true);
    // 再切回趋势，继续测筛选
    vt.querySelector('[data-v=curve]').click(); await sleep(40);

    // F3.5 按关系筛选
    var filter = q('#ixRelFilter');
    ok('F3.5 关系筛选器存在', !!filter);
    filter.click(); await sleep(30);
    var menu = q('#ixRelMenu');
    ok('F3.5 筛选菜单展开', menu && !menu.hidden);
    ok('F3.5 菜单含全部关系', menu && menu.querySelectorAll('.ix-rel-menu-i').length >= 5);
    // 选「同事」
    var colleague = Array.prototype.slice.call(menu.querySelectorAll('.ix-rel-menu-i'))
      .find(function(b){ return b.textContent.trim() === '同事'; });
    colleague.click(); await sleep(80);
    ok('F3.5 筛选后按钮文案更新', q('#ixRelFilter').textContent.trim() === '同事');
    ok('F3.5 筛选后曲线数据减少', q('#ixCurve').querySelectorAll('circle').length < beforeFilter,
       beforeFilter + '->' + q('#ixCurve').querySelectorAll('circle').length);
    // 切回全部
    q('#ixRelFilter').click(); await sleep(20);
    var all = Array.prototype.slice.call(q('#ixRelMenu').querySelectorAll('.ix-rel-menu-i'))
      .find(function(b){ return b.textContent.trim() === '全部'; });
    all.click(); await sleep(60);
    ok('F3.5 可切回全部', q('#ixRelFilter').textContent.trim() === '全部');
    ok('F3.5 全部时曲线数据恢复', q('#ixCurve').querySelectorAll('circle').length === beforeFilter);

    // 无障碍：prefers-reduced-motion
    // 说明：headless Chrome 以 file:// 加载时，外链样式表的 cssRules 受同源策略限制，
    // 故此处的规则存在性由 Python 侧直接校验 ui.css 源文本（见下方 main()）。
    ok('无障碍 reduced-motion 规则已定义', window.__RM__ === true);

    // ---------- 交互说明补充：场景详情浮层 / 场景设置抽屉 / 时间轴定位 ----------
    U.go('practice'); await sleep(80);
    var sceneBtn = q('#ixSceneBtn_practice');
    ok('P2 场景标识按钮存在', !!sceneBtn);
    ok('P2 场景标识展示三段式', sceneBtn && sceneBtn.textContent.indexOf('-') > 0,
       sceneBtn && sceneBtn.textContent);
    sceneBtn.click(); await sleep(40);
    var pop = q('#ixScenePop_practice');
    ok('P2 场景详情浮层可打开', pop && !pop.hidden);
    ok('P2 详情含四要素', pop && pop.querySelectorAll('.ix-pop-dl dt').length === 4,
       pop && pop.querySelectorAll('.ix-pop-dl dt').length);
    ok('P2 详情含重新配置入口', pop && !!pop.querySelector('[data-act=reconfig]'));
    pop.querySelector('[data-act=close]').click(); await sleep(30);
    ok('P2 详情浮层可关闭', pop.hidden === true);

    var gear = q('#ixGear_practice');
    ok('P2 场景设置入口存在', !!gear);
    gear.click(); await sleep(40);
    var drawer = q('#ixDrawer_practice');
    ok('P2 场景设置抽屉可打开', drawer && !drawer.hidden);
    ok('P2 抽屉含三个可改字段', drawer && drawer.querySelectorAll('.ix-drawer-field input').length === 3);
    // 必填校验
    drawer.querySelector('#ixDrRel_practice').value = '';
    drawer.querySelector('[data-act=save]').click(); await sleep(30);
    ok('P2 抽屉缺项时拒绝保存', drawer.hidden === false);
    // 正常保存 → 场景标识更新
    drawer.querySelector('#ixDrRel_practice').value = '同事';
    drawer.querySelector('#ixDrTopic_practice').value = '项目汇报';
    drawer.querySelector('#ixDrPurpose_practice').value = '维系关系';
    drawer.querySelector('[data-act=save]').click(); await sleep(60);
    ok('P2 抽屉保存后关闭', drawer.hidden === true);
    ok('P2 场景标识按三段式更新',
       q('#ixSceneBtn_practice').textContent === '同事-项目汇报-维系关系',
       q('#ixSceneBtn_practice').textContent);
    // 恢复默认场景，避免影响后续用例
    S.setScene({ relation: '上司', topic: '处理炫耀', purpose: '维系关系' });

    // P5 时间轴点击定位
    U.go('review_suggest1'); await sleep(90);
    var track = q('#ixTrack');
    ok('P5 时间轴存在', !!track);
    ok('P5 时间轴为 slider 语义', track && track.getAttribute('role') === 'slider');
    var tr = track.getBoundingClientRect();
    // 点击轨道 50% 处 → 约 31s
    track.dispatchEvent(new MouseEvent('click', {
      bubbles: true, clientX: tr.left + tr.width * 0.5, clientY: tr.top + 2
    }));
    await sleep(40);
    var now = q('#ixTrack').getAttribute('aria-valuenow');
    ok('P5 时间轴点击可定位', Number(now) > 25 && Number(now) < 37, 'aria-valuenow=' + now);
    ok('P5 时间轴定位后同步显示时间', q('#ixTc').textContent === '00:' + String(Number(now)).padStart(2, '0'),
       q('#ixTc').textContent);
    // 点句子 → 时间轴跳到该句起点
    var utter = qa('#p_review_suggest1 .ix-utter-node')[2];
    if (utter) {
      utter.click(); await sleep(60);
      // 该句在 SCRIPT 中对应 t=18（Figma 复盘页展示的是 SCRIPT[1..4]）
      ok('P5 点句子后时间轴跳到该句起点', Number(q('#ixTrack').getAttribute('aria-valuenow')) === 18,
         'aria-valuenow=' + q('#ixTrack').getAttribute('aria-valuenow'));
      ok('P5 点句子弹出详情抽屉', q('#ixSheet') && q('#ixSheet').hidden === false);
    }
    // P5 场景标识详情
    var sceneLink = q('#p_review_suggest1 .ix-scene-link');
    ok('P5 场景标识可点击', !!sceneLink);
    sceneLink.click(); await sleep(40);
    var pop5 = q('#ixScenePop5');
    ok('P5 场景详情浮层可打开', pop5 && !pop5.hidden);
    ok('P5 详情含四要素', pop5 && pop5.querySelectorAll('.ix-pop-dl dt').length === 4);

  }catch(e){
    window.__T__.fail.push('EXCEPTION ' + (e && e.stack ? e.stack : e));
  }
  var d=document.createElement('pre'); d.id='__RESULT__';
  d.textContent=JSON.stringify(window.__T__);
  document.body.appendChild(d);
})();
</script>
"""


def main():
    src = open(APP, encoding="utf-8").read()

    # 无障碍：reduced-motion 规则存在性由 Python 直接校验 ui.css 源文本
    # （headless Chrome 以 file:// 加载时无法读取外链样式表的 cssRules）
    css_src = open(os.path.join(GEN, "ui.css"), encoding="utf-8").read()
    rm_ok = "prefers-reduced-motion: reduce" in css_src
    src = src.replace(
        "</body>",
        "<script>window.__RM__ = %s;</script>\n</body>" % ("true" if rm_ok else "false"),
    )

    src = src.replace("</body>", HARNESS + "\n</body>")
    outdir = os.path.join(GEN, "__test__")
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "app.html")
    for name in ("store.js", "ui.js", "ui.css"):
        s = os.path.join(GEN, name)
        if os.path.exists(s):
            open(os.path.join(outdir, name), "w", encoding="utf-8").write(open(s, encoding="utf-8").read())
    open(path, "w", encoding="utf-8").write(src)

    out = subprocess.run(
        [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
         "--virtual-time-budget=25000", "--dump-dom", "file://" + path],
        capture_output=True, text=True, timeout=200,
    ).stdout
    i = out.find('id="__RESULT__"')
    if i < 0:
        print("❌ 测试脚本未产出结果")
        return 1
    i = out.find(">", i) + 1
    j = out.find("</pre>", i)
    res = json.loads(out[i:j])

    passed, failed = res["done"], res["fail"]
    print("✅ 通过 %d 项" % len(passed))
    for f in failed:
        print("❌ %s" % f)
    print("\n通过明细：")
    for p in passed:
        print("  ✓ %s" % p)
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
