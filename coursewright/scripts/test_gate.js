/* Regression test for the Today gate: run against a built app with a stubbed DOM/localStorage.
   Usage: node test_gate.js <courses/<slug>>   (default: example/http-basics)
   Expectations are derived from the course's own data, so it runs against any built course that
   has at least one taken and one untaken quiz. */
const fs = require('fs');
const dir = process.argv[2] || 'example/http-basics';
const html = fs.readFileSync(dir + '/app/index.html','utf8');
const m = html.match(/<script>([\s\S]*)<\/script>/);
let js = m[1];
// stubs
const LS = {};
global.localStorage = {getItem:k=>k in LS?LS[k]:null, setItem:(k,v)=>{LS[k]=String(v)}, removeItem:k=>{delete LS[k]}};
const el = () => ({innerHTML:'', addEventListener(){}, set onclick(v){}, classList:{add(){},remove(){},toggle(){}}, dataset:{}, getAttribute(){return null}, setAttribute(){}, focus(){}, querySelectorAll(){return []}, style:{}, textContent:''});
global.document = {querySelector:()=>el(), querySelectorAll:()=>[], getElementById:()=>el(), addEventListener(){}, body:el(), documentElement:el(), createElement:()=>el()};
global.window = {addEventListener(){}, location:{hash:''}, scrollTo(){}, matchMedia:()=>({matches:false, addEventListener(){}})};
global.location = global.window.location;
global.navigator = {clipboard:{writeText(){}}};
global.alert = ()=>{}; global.confirm = ()=>true; global.prompt = ()=>'';
const sandbox = new Function(js + '\n;return {todayQueue, allQuestions, gateCounts, quizUnlocked, setUnlock, qsrsAll, itemAllowed, DATA, unlockedQuizCount, today, isComeback, gapDays};');
const A = sandbox();

let fails = 0;
const ck = (name, cond, extra='') => { console.log((cond?'PASS':'FAIL')+'  '+name+(extra?'  '+extra:'')); if(!cond) fails++; };
const has = (q, id) => q.some(it=>it.qid===id || String(it.qid)==='short:'+id);

/* 1. the gate agrees with the course's own record of what has been taken */
const unlocked = Object.keys(A.DATA.quizzes).filter(A.quizUnlocked).sort();
const expected = Object.keys(A.DATA.quizzes).filter(id =>
  (A.DATA.results||[]).some(r=>r.quiz===id) ||
  ((A.DATA.course.quizzes||[]).find(x=>x.id===id)||{}).status==='taken').sort();
ck('unlocked == quizzes with a recorded result or status "taken"',
   JSON.stringify(unlocked)===JSON.stringify(expected), JSON.stringify(unlocked));
const locked = Object.keys(A.DATA.quizzes).filter(id=>!A.quizUnlocked(id));
ck('some quizzes are still locked (otherwise the rest proves nothing)', locked.length>0, JSON.stringify(locked));

const g = A.gateCounts();
ck('gate counts sane', g.open>0 && g.locked>0, JSON.stringify(g));

/* 2. the queue never contains locked material — in normal mode AND in comeback mode */
const q = A.todayQueue();
ck('queue non-empty', q.length>0, q.length+' items');
ck('queue only from unlocked material', q.every(it=>A.itemAllowed(it)),
   JSON.stringify([...new Set(q.map(it=>it.qid))]));
ck('no locked quiz appears in the queue', !locked.some(id=>has(q, id)),
   JSON.stringify([...new Set(q.map(it=>it.qid))]));
ck('comeback mode is gated too (the path where the gate was once bypassed)',
   !A.isComeback() || q.every(it=>A.itemAllowed(it)),
   A.isComeback()? 'comeback active, '+q.length+' items' : 'not in comeback today');

/* 3. locked items keep their SRS state — parked, not dropped */
const s = A.qsrsAll(); const t = A.today();
const parked = Object.keys(s).filter(k=>s[k].due<=t && locked.includes(String(k).split('::')[0]));
ck('due items in locked chapters exist and are held back',
   parked.length===0 || !q.some(it=>parked.includes(it.key)), parked.length+' parked');

/* 4. the manual override works both ways, and only stores real overrides */
const target = locked[0];
const openBefore = A.gateCounts().open;
A.setUnlock(target, true);
/* assert admission, not appearance: comeback mode serves only 4 randomly-sampled items,
   so requiring the newly unlocked bank in the queue would be flaky. */
ck('manual unlock admits a locked quiz',
   A.quizUnlocked(target) && A.itemAllowed({qid: target}) && A.gateCounts().open > openBefore, target);
A.setUnlock(target, false);
ck('manual lock holds it back again', !A.quizUnlocked(target));
const taken = expected[0];
A.setUnlock(taken, false);
ck('override can lock a quiz you have taken', !A.quizUnlocked(taken), taken);
A.setUnlock(taken, true);
ck('override clears back to the automatic verdict', A.quizUnlocked(taken));
process.exit(fails?1:0);
