from http.client import HTTPConnection
from contextlib import closing
from threading import Thread
import socket
import subprocess
import unittest
from flask import Flask
from field.phone import threaded_server


class TransportTests(unittest.TestCase):
    def test_idle_connection_and_websocket_do_not_block_http(self):
        app = Flask("test")
        app.add_url_rule("/", "ready", lambda:"ready")
        with threaded_server("127.0.0.1",0,app,"127.0.0.1") as server:
            Thread(target=server.serve_forever,daemon=True).start()
            address = server.server_address
            try:
                with socket.create_connection(address,timeout=2) as idle:
                    with closing(HTTPConnection(*address,timeout=2)) as client:
                        client.request("GET","/")
                        self.assertEqual(client.getresponse().read(), b"ready")
                    with closing(HTTPConnection(*address,timeout=2)) as client:
                        client.request("GET","/message",headers={"Origin":"https://invalid.example"})
                        self.assertEqual(client.getresponse().status,403)
                    subprocess.run(["node","-e","""
const ws = new (require("ws"))("ws://127.0.0.1:"+process.argv[1]+"/message?role=ios");
ws.on("open",()=>ws.ping());
ws.on("pong",async()=>{
  const r=await fetch("http://127.0.0.1:"+process.argv[1]+"/");
  if(await r.text()!=="ready") throw Error("HTTP blocked");
  ws.close(1000);
});
ws.on("close",code=>process.exit(code===1000?0:1));
""",str(address[1])],cwd="mobile",timeout=8,check=True)
            finally:
                server.shutdown()
