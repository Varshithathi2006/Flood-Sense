// One immutable directory per upload. Publish by renaming after both writes.
function queue(fs, root) {
  const path = id => root + id + "/";
  const ensure = () => fs.makeDirectoryAsync(root, { intermediates: true });
  async function enqueue(id, uri, coords) {
    await ensure();
    const stage = path("." + id);
    await fs.makeDirectoryAsync(stage);
    await fs.copyAsync({ from: uri, to: stage + "photo" });
    await fs.writeAsStringAsync(stage + "location.json", JSON.stringify(coords));
    await fs.moveAsync({ from: stage, to: path(id) });
  }
  async function ids() {
    await ensure();
    return (await fs.readDirectoryAsync(root)).filter(id => /^[a-f0-9-]{36}$/.test(id));
  }
  const discard = id => fs.deleteAsync(path(id), { idempotent: true });
  let active;
  async function drain(send) {
    const errors = [];
    for (const id of await ids()) {
      const dir = path(id);
      try {
        const location = JSON.parse(await fs.readAsStringAsync(dir + "location.json"));
        const result = await send(id, dir + "photo", location);
        if (result.id !== id) throw Error("Mismatched receipt");
        await discard(id);
      } catch (e) {
        if (!e.status || e.status === 401 || e.status >= 500 || e.status === 429) throw e;
        errors.push(id + " · " + e.message);
      }
    }
    return errors;
  }
  function flush(send) {
    if (!active) active = drain(send).finally(() => { active = null; });
    return active;
  }
  return { enqueue, ids, discard, flush };
}
module.exports = { queue };
