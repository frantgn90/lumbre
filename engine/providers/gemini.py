import subprocess as sp
import json

def run(exe,model,prompt,folder,schema,image,cfg,args):
    version=cfg.get('gemini',{}).get('mise_version')
    if version: args['env']['MISE_GEMINI_VERSION']=version
    policy=folder/'no-tools.toml'
    policy.write_text('[[rule]]\ndecision = "deny"\npriority = 999\n')
    cmd=[exe,*model,'--policy',str(policy),'--output-format','json','--prompt',
         'Responde solo en JSON.'+(' @selection.png' if image else '')]
    reply=sp.run(cmd,input=prompt.replace('@','＠'),stdout=sp.PIPE,**args)
    return json.loads(reply.stdout)['response']
