"""Assemble the local review from actual rendered PNG/MP4 evidence. No network or codecs needed at run time."""
import json,sys,hashlib,subprocess
from pathlib import Path
from fractions import Fraction
from html import escape
here=Path(__file__).resolve().parent
root=here.parent
evidence=Path('D:/2024_annual_dinner_lottery/artifacts/饭团司仪-2.6-精绘候选')
def read(f):return Path(f).read_text(encoding='utf-8-sig')
def load(f):return json.loads(read(f))
def digest(f):
 with open(f,'rb') as inp:return hashlib.file_digest(inp,'sha256').hexdigest()
def src(p):
 assert (evidence/p).resolve().is_relative_to(evidence.resolve()) and (evidence/p).is_file(),p
 return p
def fmt(m,d):
 t=d
 for k,v in m.items():t=t.replace('%%'+k+'%%',v)
 assert '%%' not in t,t[t.find('%%')-25:t.find('%%')+55]
 return t
args=sys.argv[1:]
ver=args[0] if args else 'H'
cfg=load(here/('edition-'+ver+'.json'))
spot=cfg['spot'];gallery=cfg['takes'];match=cfg['match'];align=cfg['aligned'];cue=cfg['cue']
data=dict(galleryDir=gallery,match=match,front=src(align+'/front-white.png'),gallery=[],matrix=[],films=[],scenes=[])
info=load(evidence/align/'painted.lock.json')
data['ref']=[dict(name='12 月 20 日原画',src=src(align+'/00.jpeg'),text='领结下角被手背轻轻遮住。看内孔的两峰、心尖和指下投影，检查衬衫纽扣是否仍有体积。拖动画面可移动分界线。'),
 dict(name='R27 三维',src=src(align+'/r27.png'),text='同一正面动作。比较眼神和礼服的光泽，再看上方指节的高度。三维版负责大幅转身与行走研究，精绘版侧重正面主持。')]
ref=load(evidence/gallery/'gallery.json')
assert len(ref)==31
for d in ['v2.2','v2.3','v2.4','R27','painted']:
 for k in ['wave','idle','hollow']:src(match+'/'+d+'-'+k+'.png')
tips=['手掌直立时看指腹厚度。手腕转动，肩头仍贴着西装。','看靠身体一侧的袖口，留意垂手时的腋下白缝。','拇指在握拢的三根手指外侧，金边随腕转动。','从正面看拇指与拳面的遮挡，再检查未被挤扁的腕口。','小心形与两根手指分开。切回普通手势时不应留有光斑。','注意小心形的位置和手心向上的过渡。','麦柄穿过掌底与前指之间。近看麦标四行字，上端给嘴留出空间。','放松时对照画面另一侧的袖褶和外轮廓。','检查肘窝与金扣，抬手时留意袖口厚度。','看拇指和拳面的关系，再与左手同一手势作比较。','挥手为整套手套的尺寸基准。两侧礼服明暗分别保留。','前指压在两根木筷上，注意弯肘、木芯连续性与握点。','鼓起的大红心由两手捧住，嘴和眼睛留在道具上方。','两峰与心尖都要辨认得出，衣襟能从中央透出。','亮心是独立层，切回空心时不应损伤手指。','手指和拇指合出圆角三角形，对照空心的双峰。']
accessories={18,21,26,27}
for i,r in enumerate(ref):
 for theme in ['dark','light']:src(gallery+'/'+theme+'/'+r['path'])
 tip=tips[i] if i<16 else ('对照头部附着和遮挡顺序，再到连续动作检查退出。' if i in accessories else '先看手掌、物件和前指的遮挡，再看接触影与金袖口。到连续动作检查取放。')
 role='装饰与特效' if i in accessories else '手持道具'
 data['gallery'].append(dict(name=r['name'],path=r['path'],role=role,tip=tip,L=r['frame']['L'],R=r['frame']['R']))
 assert not r['flips'] and not r['bad']
native=cfg.get('native','details-h')
high=load(evidence/native/'catalog.json')
assert len(high)==67
def add_native(kind,idx,row):
 item=high[kind+f'-{idx+1:02}']
 assert item['reference']==row['path'] and item['size']==[2336,2512]
 assert item['frame']['L']==row['L'] and item['frame']['R']==row['R']
 row['native']=src(native+'/'+item['file'])
 assert digest(evidence/row['native'])==item['sha256']
for i,row in enumerate(data['gallery']):add_native('gallery',i,row)
matrix=load(evidence/gallery/'matrix.json');assert len(matrix)==36
for i,r in enumerate(matrix):
 src(gallery+'/combos/'+r['path'])
 a,b=i//6,i%6+6
 assert r['ids']==[ref[a]['key'],ref[b]['key']] and not r['bad'] and not r['flips']
 data['matrix'].append(dict(name=ref[a]['name']+' · '+ref[b]['name'],path=r['path'],tip='左右手独立组合。先看肩、肘和腕的连贯性，再对照两只手套的比例。',L=r['frame']['L'],R=r['frame']['R']))
for i,row in enumerate(data['matrix']):add_native('matrix',i,row)
present=[[0,'挥手问好','左肩与腕口'],[2,'读名段','眨眼和口型'],[3.98,'导播撤麦','掌底、前指'],[5.13,'合拢与轻移','双峰和心尖'],[8.82,'松开再持麦','腕点归位']]
std=[[0,'起手','手套大小'],[2,'模拟读名','口型与手位'],[4,'撤下麦克风','麦柄遮挡'],[5.2,'空心与平移','指尖接触'],[8,'松手及恢复','双手分离']]
reverse=[[0,'以空心开场','指尖'],[2.4,'反向持麦','腕口'],[3.04,'半途改选','掌心方向'],[5.28,'再次合手','中间手型'],[7.68,'最后转回空心','收指']]
locked=[[0,'已锁麦','握持'],[2,'模拟读名','不抢手'],[4,'播报后','保持锁定'],[5.2,'双手靠近','麦与手指'],[8,'双手分离','保持持麦']]
def film(name,path,fps,res,line,text,notes):
 data['films'].append(dict(name=name,url=src(path),fps=fps,res=res,line=line,text=text,notes=notes))
film('开场问候',spot+'/greeting/preview.mp4',30,'1190 × 1288','推荐 · 30 fps','原速听整段问候，再点下方时间回看。重点看挥手、撤麦、收指和松手。',present)
film('手动分镜',gallery+'/manual/take.mp4',30,'850 × 920','按指令演出','固定指令，保留同一段口型和停顿。分开检查手势本身与模拟追踪的差异。',std)
film('跟随分镜',gallery+'/tracked/take.mp4',30,'850 × 920','合成肩肘腕','固定关键点驱动手臂。合拢后观察两指接触和胸前中心，松开后看是否跟回腕点。',std)
film('反向打断',gallery+'/reverse/take.mp4',30,'850 × 920','半途改选','特意在切换中途改选，放慢第 7.68 秒后的握麦转合心，观察手指与袖筒。',reverse)
film('麦克风锁定',gallery+'/locked/take.mp4',30,'850 × 920','持续持麦','这段给出合心的手部轨迹，同时固定主持手位。识别和控制优先级另见 Studio 实测。',locked)
film('开场母片',spot+'/greeting/take.mp4',60,'1700 × 1840','60 fps · 含试音','同一镜头的高分辨率母片。建议选 ½ 或 ¼ 倍速检视指尖与肩缝。',present)
film('手动母片',spot+'/manual/take.mp4',60,'1700 × 1840','60 fps · 含试音','与手动分镜使用同一套控制。原速回调可能不足，逐帧按钮按 60 帧定位。',std)
actions=[
('host','主持敬礼','持麦时用空着的左手摘帽、抬起、戴回。'),
('freeR','奖杯在手','左手托杯时由右手完成摘帽动作。'),
('down','垂手起礼','从放松姿势抬手再放下，观察帽檐接触。'),
('blocked','双手都忙','一边拿麦一边托奖杯，改为点头致意。'),
('band','戴着头带','头带与帽子互斥，手不抓空。'),
('joined','合心仍在','两指维持接触，以点头致意。'),
('abort','急停敬礼','抬帽中途改回主持手位，检查落帽、身体和腕点。'),
('swap','换成茶杯','抬帽中途改为托杯和握麦。'),
('both','改选空心','还帽以后收回手指。'),
('bare','单手势起礼','从点赞和挥手进入敬礼。'),
('cancelhat','头带打断','动作中途用头带替换帽子。'),
('hatRight','右手敬礼','握着奖杯时右手从挥手状态接近帽檐。'),
('cheerLeft','加油起礼','左腕从握拳到夹帽，注意指间接触。'),
('double','奖杯与筷子','两手占用，保留原道具。'),
('dance','Q 弹律动','全身弹起与回落。检查鞋底和帽檐跟随。'),
('dance-cup','托杯律动','看杯底在身体上下移动时是否跟住手掌。'),
('dance-pair','合心律动','检查开口和亮心是否一起跟随。'),
('cheers','应援律动','挥棒、附着装饰与身体节奏。')]
rolls=[('guest','左手六态','从垂手开始，挥手、加油、点赞、指心、小爱心再回落。'),
 ('host','右手六态','垂手、握麦、加油、点赞、挥手、拿筷子和退出。'),
 ('pairs','双手四态','从放松到捧心、空心、发光和圆角饭团，再回主持。'),
 ('return','松手接筷','不同的双手姿态松开后换筷子再回落。'),('serve','碗筷换麦','将热碗换成双手碗筷，再切回话筒和茶杯。'),
 ('feast','托物交替','金箔饭团、奖杯、招牌饭团、茶杯、食碗。'),
 ('party','扇、棒与拉炮','扇柄、双支棒、拉炮和两侧单支棒的前后手指。'),
 ('accessories','头饰与特效','汗滴与头带、墨镜、飘心和应援组合。'),
 ('mix','交叉切换','麦、奖杯、碗筷、双棒、空心接续。'),('hurry','连续急切','每 365 毫秒再改一次，故意打断未结束的动作。'),
 ('to-red','捧心进退','看红心由两掌接住，切到空心后内孔应透出衣服。'),
 ('shapes','变换内孔','连续轮换四种双手构图，检查心尖与指腹。')]
cues=[('trophy','摘帽接奖杯','看帽檐复位、手腕翻转和杯底。'),('bowl','摘帽接碗筷','两件物品应在两手都可以接住时才出现。'),('cheer','临时换棒','握柄比对。'),('join','摘帽转空心','麦克风退出后，两手才合拢。'),('press','摘帽转捧心','手型和大心一起到位。'),('names','碗筷切读名','直接注入读名保护，检查临时物件消失和连续读名间隙。'),('carry','奖杯切读名','故意不给预备时间。读名第一帧旧奖杯隐藏，切出后再接。'),('two','捧心切读名','紧急读名恢复最新的有效道具。')]
def sceneGroup(title,batches):
 items=[]
 for folder,clips in batches:
  for name,note,description in clips:
   p=folder+'/'+name
   movie=src(p+'/take.mp4');src(p+'/frames.json')
   fps=float(Fraction(subprocess.check_output(['ffprobe','-loglevel','error','-select_streams','v:0','-show_entries','stream=r_frame_rate','-of','csv=p=0',str(evidence/movie)],text=True).strip().split(',')[0]))
   items.append(dict(title=note,path=p,text=description,fps=fps))
 data['scenes'].append(dict(name=title,items=items))
sceneGroup('动作',[(cfg['acts'],actions)])
sceneGroup('组合',[(cfg['rolls'],rolls)])
sceneGroup('单件取放',[(cfg['props'],[('switch'+str(i),r['name'],'从主持中切入此项，再退出。'+data['gallery'][16+i]['tip']) for i,r in enumerate(ref[16:])])])
sceneGroup('打断与读名',[(cue,cues)])
sceneGroup('姿态极限',[(gallery,[('chest','胸前小幅跟随','检查手指相接处，内孔随胸前中心移动。'),('turns','转头、侧倾与抬臂','观察米粒和袖口随动，检查肩缝和袖褶。')]),(cfg['extreme'],[('heart','抬帽转合手','极限偏转，跨身回落时看肩头和前臂。'),('bowl','抬帽取碗','高举回位与两只手同时接碗筷。')])])
sceneGroup('逐项手势',[('index-h',[('gesture-'+str(i+1),('左手' if i<6 else '右手' if i<12 else '双手')+' · '+r['name'],r['tip']) for i,r in enumerate(data['gallery'][:16])])])
sceneGroup('两手混搭',[('index-h',[('duo-'+str(i+1),str(i//6+1)+'·'+str(i%6+1)+'　'+r['name'],'左手在画面右侧。'+r['tip']) for i,r in enumerate(data['matrix'])])])
micro=[('stick-trade','换棒再换麦'),('left-turn','双手有物切心框'),('scrub','中途反悔'),('glow-speak','发光心收起后读名'),('praise','奖杯与点赞'),('busy','碗与筷子'),('fist','热茶与加油'),('raised','奖杯与挥手'),('both','从捧大心开始'),('stick','红应援棒转麦'),('soup','筷子换麦')]
sceneGroup('换麦近看',[('handheld-h',[(k,title,('在模拟的首句前收回原有物件。留意换握时的腕点、掌心与麦标。' if i>=3 else '观察正常切换和半途改选的手指过渡。')) for i,(k,title) in enumerate(micro)])])
text=read(here/'wrap.html')
proof=read(here/('proof-'+ver+'.html'))
text=fmt(dict(LABEL='F26'+ver,HERO=spot+'/greeting/preview.mp4',POSTER=src(spot+'/greeting/poster-383.png'),PROOF=proof),text)
for k,v in {'STYLES':read(here/'style.css'),'DATA':json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c'),'APP':read(here/'app.js')}.items():
 text=text.replace('/*'+k+'*/',v)
file=evidence/('review-'+ver.lower()+'.html')
file.write_text(text,encoding='utf8')
print(file,file.stat().st_size,digest(file),sum(len(g['items']) for g in data['scenes']))
if 'index' in args:
 (evidence/'index.html').write_bytes(file.read_bytes())
