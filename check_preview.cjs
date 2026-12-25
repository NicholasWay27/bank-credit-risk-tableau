// Test the offline dashboard logic against the independently generated timing table.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const html = fs.readFileSync('dashboard.html', 'utf8');
const elements = Object.fromEntries([...html.matchAll(/ id="(\w+)"/g)].map(m => [m[1], {}]));
let click;
const document = {
  getElementById: id => elements[id],
  addEventListener(name, fn) {
    assert.equal(name, 'click');
    click = fn;
  },
};
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0], { document });
const { loan, h, del, loss, pairs, counts, kpi, reset } = elements;
const timing = fs.readFileSync('data/timing.csv', 'utf8').trim().split(/\r?\n/).slice(1);
assert.equal(timing.length, 72);
for (const line of timing) {
  const [portfolio, group, horizon, ...values] = line.split(',');
  click({ target: { dataset: { loan: portfolio } } });
  assert.equal(loan.value, portfolio);
  h.value = horizon;
  h.onchange();
  const row = [group, ...values].map(v => '<td>' + v + '</td>').join('');
  assert.ok(counts.innerHTML.includes(row), line);
  assert.equal(pairs.innerHTML.match(/<tr/g).length, 1 + 2 * (43 - Number(horizon)));
  for (const chart of [del, loss]) {
    assert.doesNotMatch(chart.innerHTML, /NaN|undefined|Infinity/);
    assert.equal(chart.innerHTML.match(/<title>/g).length, 94);
  }
}
loan.value = 'All loans and leases';
loan.onchange();
assert.match(kpi.innerHTML, /-25 bp/);
reset.onclick();
assert.equal(loan.value, 'Credit cards');
assert.equal(h.value, '1');
assert.match(kpi.innerHTML, /\+402 bp/);
console.log('72 group, portfolio and horizon checks passed, including chart points and reset.');
