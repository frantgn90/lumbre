import subprocess as sp
import base64,json

def run(exe,model,prompt,folder,schema,image,cfg,args):
    content=[dict(type='text',text=prompt)]
    if image:
        content.append(dict(type='image',source=dict(type='base64',media_type='image/png',data=base64.b64encode(image.read_bytes()).decode())))
    line=json.dumps(dict(type='user',message=dict(role='user',content=content)))+'\n'
    cmd=[exe,'-p',*model,'--no-session-persistence','--tools','','--strict-mcp-config','--input-format','stream-json','--output-format','stream-json','--verbose']
    reply=sp.run(cmd,input=line,stdout=sp.PIPE,**args)
    for line in reversed(reply.stdout.splitlines()):
        obj=json.loads(line)
        if obj.get('type')=='result' and not obj.get('is_error'): return obj['result']
    raise ValueError('Claude')
