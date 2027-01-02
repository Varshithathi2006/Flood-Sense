const test=require("node:test");
const assert=require("node:assert/strict");
const {validApiOrigin}=require("./config");
test("server config stores HTTPS origins only",()=>{
  for(const value of ["https://api.example.org","https://sub.api.example.org","https://api.example.org:8443"])
    assert.equal(validApiOrigin(value),true);
  for(const value of ["","http://api.example.org","https://user:password@example.org","https://api.example.org/path",
    "https://api.example.org?x=1","https://localhost","https://example..org","https://-bad.org","https://127.0.0.1","https://192.168.1.9","https://a.local","https://a.org:65536",
    " https://api.example.org","https://api.example.org/"])
    assert.equal(validApiOrigin(value),false,value);
});
