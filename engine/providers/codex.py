import subprocess as sp

def run(exe,model,prompt,folder,schema,image,cfg,args):
    out=folder/'answer'
    out.unlink(missing_ok=True)
    cmd=[exe,'exec',*model,'--ignore-user-config','--skip-git-repo-check','--ephemeral','--sandbox','read-only',
         '--disable','shell_tool','--disable','apps','-c','model_reasoning_effort="low"',
         '--output-schema',str(schema),'-o',str(out),'-']
    if image: cmd[2:2]=['--image',str(image)]
    sp.run(cmd,input=prompt,stdout=sp.DEVNULL,**args)
    return out.read_text()
