import bpy
old=bpy.app.driver_namespace.get('AXIOM_live',{})
if 'cleanup' in old:old['cleanup']()
import bpy, time, math
from collections import deque
from math import sin,cos,atan2,acos,hypot,pi
ns=bpy.app.driver_namespace
key='AXIOM_live'
previous=ns.get(key)
if previous and bpy.app.timers.is_registered(previous['tick']):
    bpy.app.timers.unregister(previous['tick'])
scene_name='AXIOM • ARM'
s=bpy.data.scenes[scene_name]
target=s.objects['TARGET']
for k,v in [('Tracking',True),('Kp',36.0),('Ki',0.0),('Kd',8.0)]:
    if k not in target: target[k]=v
    if k!='Tracking':target.id_properties_ui(k).update(min=0., max={'Kp':150.,'Ki':30.,'Kd':30.}[k])
history=deque(maxlen=1200)
state=dict(last=time.monotonic(),acc=0.,v=[0.,0.],I=[0.,0.],t=0.,status='ready')
def reset():
    state.update(v=[0.,0.],I=[0.,0.],acc=0.)
path={'mode':'','points':deque(maxlen=241)}
def point(mode,u):
    return (.84+.22*cos(u),0,.93+(.22*sin(u) if mode=='CIRCLE' else .155*sin(2*u)))
def trail(name,points):
    o=s.objects.get(name)
    if not o:
        c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.bevel_resolution=2
        c.bevel_depth=.0023 if name=='AX.Ref' else .004
        o=bpy.data.objects.new(name,c);s.collection.objects.link(o)
        o.hide_select=True;c.materials.append(bpy.data.materials['Pilot' if name=='AX.Ref' else 'Ion'])
    c=o.data
    if not points:
        o.hide_viewport=True;o.hide_render=True;return
    if o.hide_viewport:o.hide_viewport=False;o.hide_render=False
    if not c.splines or len(c.splines[0].points)!=len(points):
        c.splines.clear();sp=c.splines.new('POLY');sp.points.add(len(points)-1)
    c.splines[0].points.foreach_set('co',[v for p in points for v in (*p,1.)])
    c.update_tag()
def playback(mode):
    t=s.objects['TARGET']
    if mode=='STOP':
        if not path['mode']:return
        path['mode']=''
        s.camera.data.lens=path['lens'];s.eevee.taa_samples=path['samples']
        for n in ('AX.Ref','AX.Probe'):trail(n,[])
        t.location=path['home'];t['Tracking']=path['tracking']
        for name,rot in path['pose'].items():s.objects[name].rotation_euler.y=rot
        reset();history.clear();return
    if not path['mode']:
        path.update(lens=s.camera.data.lens,samples=s.eevee.taa_samples)
        s.camera.data.lens=min(43,s.camera.data.lens);s.eevee.taa_samples=3
        path.update(home=tuple(t.location),tracking=t['Tracking'],pose={n:s.objects[n].rotation_euler.y for n in ('JNT_Shoulder','JNT_Elbow')})
    path.update(mode=mode,elapsed=0.,phase=0.,start=tuple(t.location),count=0,sq=0.,peak=0.,rms=0.)
    path['points'].clear()
    trail('AX.Ref',[point(mode,i*pi/120) for i in range(241)])
    trail('AX.Probe',[])
    t['Tracking']=True
    ui.update(test=False,msg='')
    reset();history.clear();state['last']=time.monotonic()
if 'Period' not in target:target['Period']=5.0
target.id_properties_ui('Period').update(min=3.5,max=12.)
cell={'active':False,'status':'Ready','logs':[],'held':False}
def jaw(gap):
    for j in (-1,1):s.objects['CELL.Jaw'+str(j)].location.x=j*gap
def factory(mode):
    t=s.objects['TARGET'];case=s.objects['CELL.Cargo']
    if mode=='RESET':
        if cell['active']:
            for k,v in cell['old'].items():t[k]=v
            t.location=cell['origin']
            for n,v in cell['angles'].items():s.objects[n].rotation_euler.y=v
            reset()
        cell.update(active=False,held=False,status='Ready');jaw(.139);case.location=(.63,0,.31)
        return
    if cell['active'] or tune['busy']:return
    if path['mode']:playback('STOP')
    ui.update(test=False,msg='')
    x=.63 if case.location.x<.96 else 1.29
    y=1.92-x
    cell.update(active=True,old={k:t[k] for k in ('Tracking','Kp','Ki','Kd')},origin=tuple(t.location),angles={n:s.objects[n].rotation_euler.y for n in ('JNT_Shoulder','JNT_Elbow')},logs=[],held=False,index=0,time=0.,start=tuple(t.location),dest=y,
        moves=[('Approach',x,.89,1.25),('Lower',x,.503,.88),('Grip',x,.503,.38),('Lift',x,.89,.95),('Transfer',y,.89,1.55),('Place',y,.503,.95),('Release',y,.503,.38),('Retract',y,.89,.94)])
    t['Tracking']=True;t['Kp']=110.;t['Kd']=18.;t['Ki']=0.
    reset();history.clear();jaw(.139)
def command_cell(t,dt):
    name,x,z,d=cell['moves'][cell['index']]
    cell['status']=name;cell['time']+=min(.085,dt)
    f=min(1,cell['time']/d);f=f*f*(3-2*f)
    t.location=[i+(j-i)*f for i,j in zip(cell['start'],(x,0,z))]
    if name=='Grip':jaw(.139-.028*f)
    if name=='Release':jaw(.111+.028*f)
def update_cell(t,q,v):
    if not s.objects.get('CELL.Wrist'):return
    w=s.objects['CELL.Wrist']
    if abs(w.rotation_euler.y-sum(q))>1e-7:w.rotation_euler.y=sum(q)
    if not cell['active']:return
    x=.9*cos(q[0])+.7*cos(sum(q));z=.5+.9*sin(q[0])+.7*sin(sum(q))
    case=s.objects['CELL.Cargo']
    if cell['held']:case.location=(x,0,max(.31,z-.193))
    name,tx,tz,d=cell['moves'][cell['index']]
    err=hypot(x-tx,z-tz)
    if cell['time']<d or err>.00035 or max(map(abs,v))>.005:return
    if name=='Grip':cell['held']=True
    if name=='Place':
        cell['held']=False;case.location=(tx,0,.31)
    cell['logs'].append((name,round(err*1000,3),cell['held']))
    cell.update(time=0.,start=tuple(t.location),index=cell['index']+1)
    if cell['index']==len(cell['moves']):
        cell.update(active=False,status='Delivered to '+('B' if tx>1 else 'A'))
        for k,val in cell['old'].items():t[k]=val
        reset()
import os, subprocess
handdir=bpy.path.abspath("//").rstrip(os.sep)
hand={'p':None,'msg':'Camera off'}
def launch_camera(test=False):
    env={k:v for k,v in os.environ.items() if not k.startswith(('PYTHON','DYLD_'))}
    return subprocess.Popen([handdir+'/.venv/bin/python', '-u',handdir+'/camera.py']+(['--test'] if test else []),cwd=handdir,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE if test else subprocess.DEVNULL,stdin=subprocess.DEVNULL)
def hand_start():
    if cell['active'] or tune['busy'] or path['mode'] or hand['p']:return
    t=s.objects['TARGET']
    if not all(os.path.isfile(os.path.join(handdir,f)) for f in ('.venv/bin/python','camera.py','hand.task')):
        hand['msg']='Run setup.sh first';return
    p=launch_camera()
    os.set_blocking(p.stdout.fileno(),False)
    hand.update(p=p,msg='Starting camera…',held=False,closed=False,old={k:t[k] for k in ('Tracking','Kp','Ki','Kd')},last=0.,mode='lost',wait=0,buf=b'',home=tuple(s.objects['CELL.Cargo'].location))
    ui.update(test=False,msg='')
    t['Tracking']=True;t['Kp']=120.;t['Kd']=17.;t['Ki']=0.
    reset()
def hand_stop(msg='Camera off'):
    p=hand['p']
    if not p:return
    hand['p']=None
    if p.poll() is None:p.terminate()
    p.stdout.close()
    t=s.objects['TARGET']
    if hand['held']:s.objects['CELL.Cargo'].location=hand['home']
    jaw(.139)
    for k,v in hand['old'].items():t[k]=v
    t.location=s.objects['TCP'].matrix_world.translation
    hand.update(held=False,msg=msg)
    reset()
def gesture(t,mode,u,v,dt):
    if mode not in ('open','close'):
        hand['msg']='Paused • fist' if mode=='pause' else 'Waiting for hand'
        hand['mode']=mode;hand['wait']=0;reset();return False
    if mode!=hand['mode']:hand['wait']=0
    hand['mode']=mode;hand['wait']+=1
    x=.5+.89*u;z=.503+.66*v
    dock=.63 if x<.96 else 1.29
    if z<.62 and abs(x-dock)<.102:x,z=dock,.503
    else:z=max(.64,z)
    z=min(z,.5+math.sqrt(max(0,1.53**2-x*x)))
    dx,dz=x-t.location.x,z-t.location.z
    f=min(1.,min(.07,dt)*.72/max(.00001,hypot(dx,dz)),dt*10)
    t.location=(t.location.x+dx*f,0,t.location.z+dz*f)
    hand['msg']='Pinch' if mode=='close' else 'Open'
    if hand['wait']>=2:hand['closed']=mode=='close'
    return True
def read_camera(t,dt):
    p=hand['p']
    rc=p.poll()
    if rc is not None:
        tail=(hand.get('buf',b'')+(p.stdout.read(65000) or b'')).decode(errors='ignore')
        reasons={11:'Camera unavailable • check access',12:'No frames after 90 retries',21:'Stopped by Esc',22:'Preview closed',23:'Preview unavailable',24:'Simulation complete',0:'Camera helper exited'}
        message=reasons.get(rc,'Camera exit %s'%rc)
        for ln in tail.splitlines():
            if ln.startswith('fault '):message=ln[:50]
        hand_stop(message);return False
    if bpy.context.scene!=s:
        hand_stop('Scene changed');return False
    chunk=p.stdout.read(65000)
    now=time.monotonic()
    if chunk:
        lines=(hand['buf']+chunk).split(b'\n');hand['buf']=lines.pop()
        for line in reversed(lines):
            if line.startswith(b'fault '):
                hand_stop(line.decode(errors='ignore')[:50]);return False
            try:
                mode,x,y,stamp=line.decode().split()
                u,v,last=float(x),float(y),float(stamp)
                if 0<=u<=1 and 0<=v<=1:
                    hand.update(last=last,data=(mode,u,v));break
            except ValueError:pass
    if now-hand['last']>.32:reset();hand['msg']='Waiting for camera';return False
    return gesture(t,*hand['data'],dt)
def grasp(x,z):
    case=s.objects['CELL.Cargo']
    if hand['closed'] and not hand['held'] and hypot(x-case.location.x,z-.503)<.017:
        hand.update(held=True,home=tuple(case.location))
    if hand['held']:
        case.location=(x,0,max(.31,z-.193))
        dock=.63 if x<.96 else 1.29
        if not hand['closed'] and hypot(x-dock,z-.503)<.017:
            case.location=(dock,0,.31);hand['held']=False;hand['msg']='Delivered'
        else:hand['msg']='Holding • open over dock'
    jaw(.111 if hand['held'] or hand['closed'] else .139)
def tick():
    s=bpy.data.scenes.get(scene_name)
    if not s:return None
    sh,el,t,tip=[s.objects.get(n) for n in ('JNT_Shoulder','JNT_Elbow','TARGET','TCP')]
    if None in (sh,el,t,tip):return None
    now=time.monotonic()
    dt=min(.45 if path['mode'] else .08,now-state['last']);state['last']=now
    if hand['p']:
        try:
            if not read_camera(t,dt):
                state['status']='paused';return .04
        except Exception as exc:
            hand_stop('Bridge: '+type(exc).__name__);return .04
    if cell['active'] and bpy.context.scene==s:command_cell(t,dt)
    if bpy.context.scene!=s or not t.get('Tracking',False):
        reset();state['status']='paused';return .08
    x,y,z=t.location-sh.location
    L,M=el.location.x,tip.location.x
    d=hypot(x,z)
    if not path['mode'] and (abs(y)>.0001 or not abs(L-M)<=d<=L+M or t.location.z<.04):
        reset();state['status']='out of range';return .04
    b=-acos(max(-1,min(1,(d*d-L*L-M*M)/(2*L*M))))
    a=atan2(z,x)-atan2(M*sin(b),L+M*cos(b))
    goal=[a,b]
    q=[-sh.rotation_euler.y,-el.rotation_euler.y]
    gains=tuple(float(t[k]) for k in ('Kp','Ki','Kd'))
    if gains!=state.get('gains'):
        if path['mode']:path.update(count=0,sq=0.,peak=0.,rms=0.)
        state.update(gains=gains,I=[0.,0.])
    kp,ki,kd=gains
    h=1/120
    state['acc']+=dt
    v,I=state['v'],state['I']
    while state['acc']>=h:
        state['acc']-=h;state['t']+=h
        if path['mode']:
            path['elapsed']+=h
            f=min(1.,path['elapsed']/.8)
            if f>=1:path['phase']+=2*pi*h/t['Period']
            f=f*f*(3-2*f)
            tx,_,tz=[i+(j-i)*f for i,j in zip(path['start'],point(path['mode'],path['phase']))]
            x,z=tx,tz-.5
            b=-acos(max(-1,min(1,(x*x+z*z-L*L-M*M)/(2*L*M))))
            goal=[atan2(z,x)-atan2(M*sin(b),L+M*cos(b)),b]
        for j in range(2):
            e=(goal[j]-q[j]+pi)%(2*pi)-pi
            raw=kp*e+ki*I[j]-kd*v[j]
            if ki and (abs(raw)<20 or raw*e<0):
                I[j]=max(-4/ki,min(4/ki,I[j]+h*e))
            v[j]+=h*(max(-20,min(20,raw))-v[j])
            q[j]+=h*v[j]
        history.append((state['t'],*q,*goal,*v))
        if path['mode'] and path['elapsed']>=.8:
            px=L*cos(q[0])+M*cos(sum(q));pz=L*sin(q[0])+M*sin(sum(q))
            error=hypot(px-x,pz-z)*1000
            path['count']+=1;path['sq']+=error**2
            path['peak']=max(error,path['peak']);path['rms']=(path['sq']/path['count'])**.5
            if path['count']%4==0:path['points'].append((px,0,pz+sh.location.z))
    if path['mode'] and path['elapsed']>0 and 'tx' in locals():
        t.location=(tx,0,tz)
        if len(path['points'])>1:trail('AX.Probe',path['points'])
    for joint,angle in zip((sh,el),q):
        if abs(joint.rotation_euler.y+angle)>1e-8:joint.rotation_euler.y=-angle
    update_cell(t,q,v)
    if hand['p']:grasp(.9*cos(q[0])+.7*cos(sum(q)),.5+.9*sin(q[0])+.7*sin(sum(q)))
    state.update(status='tracking',goal=goal)
    return 1/60
def telemetry():
    s=bpy.data.scenes[scene_name]
    t=s.objects['TARGET']
    return dict(status=state['status'],samples=len(history),gains=state.get('gains'),error_mm=round(1000*(s.objects['TCP'].matrix_world.translation-t.location).length,4),angles=[round(-math.degrees(s.objects[n].rotation_euler.y),3) for n in ('JNT_Shoulder','JNT_Elbow')])
ns[key]=dict(tick=tick,history=history,telemetry=telemetry,state=state)
bpy.app.timers.register(tick,first_interval=.01)
import gpu,blf
from gpu_extras.batch import batch_for_shader
from bpy.app.handlers import persistent
runtime=ns[key]
runtime['cell']=cell
runtime['hand']=hand
ui={'show':True,'test':False,'msg':'','last':0}
runtime['ui']=ui
tune={'busy':False,'message':'Both paths • current loop speed'}
runtime['tune']=tune
keys=('Kp','Ki','Kd')
def gains_now():
    return tuple(float(s.objects['TARGET'][k]) for k in keys)
def apply_gains(g):
    t=s.objects['TARGET']
    for key,val in zip(keys,g):t[key]=val
    state['I']=[0.,0.]
    if path['mode']:
        path.update(count=0,sq=0.,peak=0.,rms=0.)
        path['points'].clear()
def tracks(period):
    frames=round(120*period)
    result=[]
    for mode in ('CIRCLE','EIGHT'):
        rows=[]
        for i in range(frames+1):
            x,_,z=point(mode,2*pi*i/(period*120))
            z-=.5
            b=-acos((x*x+z*z-1.30)/1.26)
            a=atan2(z,x)-atan2(.7*sin(b),.9+.7*cos(b))
            rows.append((x,z,a,b))
        result.append(rows)
    return result
def evaluate(g,tests):
    kp,ki,kd=g
    h=1/120
    results=[]
    for rows in tests:
        q=list(rows[0][2:]);v=[0.,0.];I=[0.,0.]
        sq=peak=0.
        for x,z,a,b in rows[1:]:
            goal=(a,b)
            for j in range(2):
                e=(goal[j]-q[j]+pi)%(2*pi)-pi
                raw=kp*e+ki*I[j]-kd*v[j]
                if ki and (abs(raw)<20 or raw*e<0):
                    I[j]=max(-4/ki,min(4/ki,I[j]+h*e))
                v[j]+=h*(max(-20,min(20,raw))-v[j])
                q[j]+=h*v[j]
            err=1000*hypot(.9*cos(q[0])+.7*cos(sum(q))-x,.9*sin(q[0])+.7*sin(sum(q))-z)
            sq+=err**2;peak=max(peak,err)
        results.extend([(sq/(len(rows)-1))**.5,peak])
    return tuple(results)
def autotune(action):
    if action=='CANCEL':
        tune.update(busy=False,message='Cancelled • gains unchanged');return
    if action=='REVERT':
        if 'undo' in tune:apply_gains(tune.pop('undo'))
        tune.update(busy=False,message='Previous gains restored');return
    period=float(s.objects['TARGET']['Period'])
    base=gains_now()
    choices=[base]+[(p,i,d) for p in (60.,90.,120.,150.) for i in (0.,4.) for d in (3.,4.5,6.,8.,10.)]
    tune.update(busy=True,period=period,base=base,tests=tracks(period),choices=choices,results=[],message='Benchmarking…')
def tune_step():
    if not tune['busy']:return
    if gains_now()!=tune['base'] or s.objects['TARGET']['Period']!=tune['period']:
        autotune('CANCEL');tune['message']='Settings changed • retry';return
    results=tune['results'];choices=tune['choices']
    for _ in range(2):
        g=choices[len(results)]
        c,cp,e,ep=evaluate(g,tune['tests'])
        score=(c+e)/2+.18*max(cp,ep)
        results.append((score,g,(c,cp,e,ep)))
        if len(results)==len(choices):break
    tune['message']='Testing %d / %d'%(len(results),len(choices))
    if len(results)<len(choices):return
    best=min(results,key=lambda x:x[0]);tune.update(busy=False,best=best)
    if best[0]<results[0][0]*.999:
        tune['undo']=tune['base']
        apply_gains(best[1])
        tune['message']='Applied • score down %.1f%%'%(100*(1-best[0]/results[0][0]))
    else:tune['message']='Current gains retained'
def run(mode):
    if mode=='CAMOFF':return hand_stop()
    if mode=='CAMON':return hand_start()
    if hand['p']:return
    if mode in ('SHIP','RESET'):return factory(mode)
    if cell['active']:return
    if mode in ('AUTO','REVERT','CANCEL'):return autotune(mode)
    s=bpy.data.scenes[scene_name];t=s.objects['TARGET']
    if mode in ('STOP','CIRCLE','EIGHT'):return playback(mode)
    if mode!='HUD' and path['mode']:playback('STOP')
    if mode=='BACK':
        if 'before' not in ui:return
        t.location=ui.pop('before')
        for k,v in ui.pop('saved').items():t[k]=v
        for name,angle in ui.pop('pose').items():s.objects[name].rotation_euler.y=angle
        ui.update(test=False,msg='',trace=[]);reset();history.clear();return
    if mode=='HUD':ui['show']=not ui['show'];return
    if 'before' not in ui:
        ui['before']=tuple(t.location)
        ui['saved']={k:t[k] for k in ('Tracking','Kp','Ki','Kd')}
        ui['pose']={n:s.objects[n].rotation_euler.y for n in ('JNT_Shoulder','JNT_Elbow')}
    if mode in ('LOW','HIGH'):
        t['Kp']=36.;t['Ki']=0.;t['Kd']=1. if mode=='LOW' else 9.8
    t['Tracking']=True
    s.objects['JNT_Shoulder'].rotation_euler.y=-pi/6
    s.objects['JNT_Elbow'].rotation_euler.y=pi/2
    t.location=(.45+.7*math.cos(pi/6),0,.5+.9*math.sin(pi/3)-.35)
    reset();history.clear();state.update(t=0.,last=time.monotonic())
    ui.update(test=True,show=True,pos=tuple(t.location),trace=[],msg='',preset=mode,settings=tuple(t[k] for k in ('Kp','Ki','Kd')))
runtime['run']=run
runtime['path']=path
class AXIOM_OT_action(bpy.types.Operator):
    bl_idname='axiom.action'
    bl_label='AXIOM control'
    action:bpy.props.StringProperty()
    def execute(self,context):
        run(self.action);return {'FINISHED'}
class AXIOM_PT_tuner(bpy.types.Panel):
    bl_idname='AXIOM_PT_tuner'
    bl_label='AXIOM   /   PID Tuner'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='AXIOM'
    @classmethod
    def poll(cls,c):return c.scene.name==scene_name and 'TARGET' in c.scene.objects
    def draw(self,c):
        l=self.layout;t=c.scene.objects['TARGET']
        cam=l.box()
        cam.label(text='ONE HAND  /  '+hand['msg'])
        if hand['p']:
            cam.operator('axiom.action',text='Stop Camera',icon='PAUSE').action='CAMOFF'
            cam.label(text='Pinch: grab    Fist: pause')
            cam.label(text='Open over dock to release')
            return
        row=cam.row();row.enabled=not(cell['active'] or tune['busy'] or path['mode'])
        row.operator('axiom.action',text='Start Camera',icon='CAMERA_DATA').action='CAMON'
        b=l.box();b.label(text='TRANSFER CELL   /   '+cell['status'])
        row=b.row(align=True)
        if not cell['active'] and not tune['busy']:row.operator('axiom.action',text='Pick + Place',icon='PLAY').action='SHIP'
        row.operator('axiom.action',text='Reset cell').action='RESET'
        if cell['active']:
            b.label(text='Stage %d / 8    •    %s'%(cell['index']+1,'Holding' if cell['held'] else 'Open / docked'))
            return
        l.prop(t,'["Tracking"]',text='Track target',toggle=True)
        for k in ('Kp','Ki','Kd'):l.prop(t,'["'+k+'"]',text=k,slider=True)
        g=l.box()
        row=g.row(align=True)
        row.operator('axiom.action',text='Cancel' if tune['busy'] else 'Auto Tune',icon='DRIVER').action='CANCEL' if tune['busy'] else 'AUTO'
        if not tune['busy'] and 'undo' in tune:row.operator('axiom.action',text='Undo Tune').action='REVERT'
        g.label(text=tune['message'])
        if not tune['busy'] and 'best' in tune and 'results' in tune and len(tune['results'])==len(tune['choices']):
            for n,i in (('Circle',0),('Figure 8',2)):
                g.label(text='%s RMS  %.1f → %.1f mm'%(n,tune['results'][0][2][i],tune['best'][2][i]))
        b=l.box();b.label(text='TRAJECTORY   /   '+(path['mode'] or 'Manual'))
        row=b.row(align=True)
        for k,n in [('CIRCLE','Circle'),('EIGHT','Figure 8')]:row.operator('axiom.action',text=n).action=k
        b.prop(t,'["Period"]',text='Seconds / loop',slider=True)
        row=b.row();row.enabled=bool(path['mode'])
        row.operator('axiom.action',text='Stop + restore pose',icon='PAUSE').action='STOP'
        b.label(text='Orange: target    Cyan: probe')
        if path.get('count'):b.label(text='RMS %.1f   Peak %.1f mm'%(path['rms'],path['peak']))
        l.separator();l.label(text='Shoulder test    30°  →  60°')
        row=l.row(align=True)
        for a,n in [('LOW','Oscillate'),('HIGH','Damped')]:row.operator('axiom.action',text=n).action=a
        l.operator('axiom.action',text='Test current gains').action='CUSTOM'
        row=l.row();row.enabled='before' in ui
        row.operator('axiom.action',text='Undo test • pose + gains',icon='LOOP_BACK').action='BACK'
        l.operator('axiom.action',text='Toggle live graph').action='HUD'
        box=l.box();d=telemetry()
        box.label(text=d['status'].upper()+'    %.2f mm'%d['error_mm'])
        box.label(text='Shoulder %.1f°   Elbow %.1f°'%tuple(d['angles']))
        if ui['msg']:box.label(text=ui['msg'])
        l.prop(t,'location',index=0,text='Target X')
        l.prop(t,'location',index=2,text='Target Z')
def refresh():
    if ns.get(key) is not runtime or scene_name not in bpy.data.scenes:return None
    t=bpy.data.scenes[scene_name].objects.get('TARGET')
    if not t:return None
    if tune['busy'] and bpy.context.scene==s:tune_step()
    if ui['test']:
        if tuple(t.location)!=ui['pos'] or not t['Tracking'] or ui['settings']!=tuple(t[k] for k in ('Kp','Ki','Kd')):
            ui.update(test=False,msg='')
        elif len(ui['trace'])<600 and history:
            data=list(history)[:600];ui['trace']=data
            peak=max(0,(max(math.degrees(v[1]) for v in data)-60)/.3)
            last=max((i for i,v in enumerate(data) if abs(math.degrees(v[1])-60)>.6),default=-1)
            settle=('%.2f s'%((last+2)/120) if last<598 else '>5 s') if len(data)==600 else 'running'
            ui['msg']='Peak +%.1f%%   •   %s'%(peak,settle)
            if len(data)==600 and ui['preset']=='LOW':ui['low']=data
    if bpy.context.screen:
        for a in bpy.context.screen.areas:
            if a.type=='VIEW_3D':a.tag_redraw()
    return .06
def draw():
    c=bpy.context
    if c.scene.name!=scene_name or not ui['show'] or not history:return
    x=26;y=30;w=min(490,c.region.width*.39);h=182
    cyan=(.06,.91,1,1);amber=(1,.48,.1,1);white=(.88,.94,1,1)
    shader=gpu.shader.from_builtin('UNIFORM_COLOR')
    def line(points,color,kind='LINE_STRIP'):
        if len(points)<2:return
        batch=batch_for_shader(shader,kind,{'pos':points});shader.bind();shader.uniform_float('color',color);batch.draw(shader)
    def label(a,b,txt,col,size=16):
        blf.position(0,a,b,0);blf.size(0,size);blf.color(0,*col);blf.draw(0,txt)
    gpu.state.blend_set('ALPHA')
    try:
        line([(x,y),(x+w,y),(x+w,y+h),(x,y+h)],(.006,.016,.034,.92),'TRI_FAN')
        data=ui['trace'] if ui['test'] else list(history)[-600:]
        label(x+16,y+151,'AXIOM    /    SHOULDER     •     5 s',white)
        if not data:return
        values=[math.degrees(r[j]) for r in data for j in (1,3)]
        lo=min([20]+values);hi=max([85]+values)
        def yy(v):return y+38+94*(v-lo)/(hi-lo)
        for v in (30,60,80):
            label(x+9,yy(v)-5,str(v)+'°',white,12)
            line([(x+48,yy(v)),(x+w-14,yy(v))],(.28,.4,.53,.55))
        def curve(rows,j,col):line([(x+48+i*(w-62)/599,yy(math.degrees(r[j]))) for i,r in enumerate(rows)],col)
        gpu.state.line_width_set(2)
        if ui['test'] and 'low' in ui and ui['preset']!='LOW':curve(ui['low'],1,amber)
        curve(data,3,white);curve(data,1,cyan)
        label(x+15,y+10,ui['msg'] or 'Actual %.1f°    Target %.1f°'%(math.degrees(data[-1][1]),math.degrees(data[-1][3])),cyan,15)
        if ui['test'] and 'low' in ui and ui['preset']!='LOW':label(x+w-133,y+10,'Orange  Kd 1',amber,14)
    finally:
        gpu.state.line_width_set(1);gpu.state.blend_set('NONE')
def cleanup(*args):
    hand_stop()
    for fn in (tick,refresh):
        if bpy.app.timers.is_registered(fn):bpy.app.timers.unregister(fn)
    bpy.types.SpaceView3D.draw_handler_remove(handle,'WINDOW')
    for cls in (AXIOM_PT_tuner,AXIOM_OT_action):bpy.utils.unregister_class(cls)
    if cleanup in bpy.app.handlers.load_pre:bpy.app.handlers.load_pre.remove(cleanup)
for cls in (AXIOM_OT_action,AXIOM_PT_tuner):bpy.utils.register_class(cls)
handle=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL')
runtime['cleanup']=cleanup
bpy.app.handlers.load_pre.append(cleanup)
bpy.app.timers.register(refresh)
