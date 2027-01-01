// Release checks using only Node built-ins. Do not execute the downloaded application.
const fs = require('node:fs')
const vm = require('node:vm')
const assert = require('node:assert/strict')
const zlib = require('node:zlib')
const html = fs.readFileSync(process.argv[2] || 'Surgical-Baffle-Planner.html', 'utf8')
const script = html.split('<script>')[1].split('</script>')[0]
new vm.Script(script)
const data = JSON.parse(script.slice('const embedded='.length, script.indexOf(';\n')))
const unpack = key => zlib.gunzipSync(Buffer.from(data[key], 'base64'))
const cases = ['000','025','034','035']
const profiles = fs.readFileSync(__dirname+'/../docs/sections.csv', 'utf8')
  .trim().split('\n').slice(1).map(line => line.split(',').map(Number))
for (const id of cases) {
  const meta = JSON.parse(unpack(id+'meta'))
  const n = meta.shape.reduce((a,b) => a*b)
  assert.equal(n, unpack(id+'volume').length)
  for (const label of ['vsd','labels']) {
    const buffer = unpack(id+label)
    assert.equal(buffer.length - buffer.readFloatLE(108), n)
    assert.deepEqual([42,44,46].map(i => buffer.readInt16LE(i)),meta.shape)
  }
  const routes = unpack(id+'routes')
  const {rows} = JSON.parse(routes.subarray(4,4+routes.readUInt32LE(0)))
  assert.equal(rows.length,288)
  assert(rows.every(r => r.area.length === 49 && r.area.every(a => a > 0)))
  if (id === '000') {
    assert.equal(profiles.length,147)
    for (const [number,length,index,area] of profiles) {
      const row = rows[number-1]
      assert(Math.abs(row.path-length) < .00001)
      assert.equal(row.area[index-1],area)
    }
  }
  const state = JSON.parse(unpack('/api/pipeline/'+id))
  assert.equal(state.state,'ready')
  const result = JSON.parse(unpack('/api/pipeline/'+id+'/'+state.run+'/result'))
  assert.equal(result.study,id)
  console.log(id, meta.shape, rows.length, 'designs')
}
