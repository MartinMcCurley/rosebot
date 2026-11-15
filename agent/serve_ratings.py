import sys,pathlib,pickle,threading
sys.path.insert(0,str(pathlib.Path('RoseAI/ui').resolve()))
import server
if server.ROSE.attach():
    from ratings_snapshot import save_snapshot
    save_snapshot(server.ROSE)
else:
    print(server.ROSE.error,flush=True)
print('Ready',len(server.ROSE.players),flush=True)
server.ThreadingHTTPServer(('127.0.0.1',server.PORT),server.Handler).serve_forever()
