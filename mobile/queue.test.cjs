const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const { queue } = require("./queue");
const adapter = {
  makeDirectoryAsync: p => fs.mkdir(p, { recursive: true }),
  copyAsync: ({from,to}) => fs.copyFile(from,to),
  moveAsync: ({from,to}) => fs.rename(from,to),
  deleteAsync: p => fs.rm(p, {recursive:true}),
  writeAsStringAsync: fs.writeFile, readAsStringAsync: p => fs.readFile(p,"utf8"),
  readDirectoryAsync: fs.readdir
};
test("durability, owner separation, reconnect and replay", async t => {
  const root = await fs.mkdtemp(require("node:os").tmpdir()+"/field-");
  t.after(() => fs.rm(root,{recursive:true}));
  const id = "a".repeat(36);
  const make = () => queue(adapter,root+"/one/");
  await fs.writeFile(root+"/fixture","test only");
  await make().enqueue(id,root+"/fixture",{latitude:0,longitude:1});
  await fs.unlink(root+"/fixture");
  assert.deepEqual(await queue(adapter,root+"/two/").ids(),[]);
  await assert.rejects(make().flush(async () => { throw Error("offline"); }));
  await assert.rejects(make().flush(async () => ({id:"wrong"})));
  const q = make();
  assert.deepEqual(await q.ids(),[id]);
  let sends=0;
  async function send(key,file,pos) {
    sends++;
    assert.equal(await fs.readFile(file,"utf8"),"test only");
    assert.equal(key,id);
    assert.deepEqual(pos,{latitude:0,longitude:1});
    return {id};
  }
  await Promise.all([q.flush(send),q.flush(send)]);
  assert.equal(sends,1);
  assert.deepEqual(await make().ids(),[]);
});

test("auth failures and server errors keep the original ID and location for retry", async t => {
  const root = await fs.mkdtemp(require("node:os").tmpdir()+"/field-test-");
  t.after(() => fs.rm(root,{recursive:true}));
  const id = "b".repeat(36);
  const q = queue(adapter,root+"/user/");
  await fs.writeFile(root+"/image","fixture");
  await q.enqueue(id,root+"/image",{latitude:-2,longitude:0});
  for (const status of [401,429,503]) {
    await assert.rejects(q.flush(async () => { throw Object.assign(Error("fixture"),{status}); }));
    assert.deepEqual(await q.ids(),[id]);
  }
  assert.equal((await q.flush(async () => {throw Object.assign(Error("collision"),{status:409});})).length,1);
  assert.deepEqual(await q.ids(),[id]);
  await q.flush(async (key,uri,loc) => {
    assert.equal(key,id);
    assert.equal(await fs.readFile(uri,"utf8"),"fixture");
    assert.deepEqual(loc,{latitude:-2,longitude:0});
    return {id};
  });
  assert.deepEqual(await q.ids(),[]);
});
