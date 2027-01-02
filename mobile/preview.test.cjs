const test = require("node:test");
const assert = require("node:assert/strict");
const {previewOrigin} = require("./preview.cjs");
test("HTTP preview limited to canonical private IPv4 and port 8081",()=>{
  for (const ip of ["10.2.3.4","172.16.0.2","172.31.255.1","192.168.0.11"])
    assert.equal(previewOrigin(ip),"http://"+ip+":8081");
  for (const ip of ["","127.0.0.1","8.8.8.8","0.0.0.0","10.256.0.1","10.00.0.1","172.15.1.2",
    "172.32.0.2","192.168.1.1:3000","10.0.0.1@host","10.0.0.1/","10.0.0.1.example"])
    assert.equal(previewOrigin(ip),"");
});

test("private secondary port and reject arbitrary ports",()=>{
  assert.equal(previewOrigin("192.168.0.5","8082"),"http://192.168.0.5:8082");
  assert.equal(previewOrigin("192.168.0.5","8083"),"http://192.168.0.5:8083");
  assert.equal(previewOrigin("192.168.0.5","9090"),"");
});
