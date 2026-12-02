const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { test } = require('node:test');
const vm = require('node:vm');

const app = vm.createContext({
    window: { matchMedia: () => ({ addEventListener() {} }) },
    document: { readyState: 'loading', addEventListener() {} },
});
vm.runInContext(readFileSync('web/app.js', 'utf8'), app);
const { timelineGroups, charts } = vm.runInContext('({ timelineGroups, charts: equationCharts })', app);
const plain = value => JSON.parse(JSON.stringify(value));

const equations = {
    bert: {
        mlm: { name: 'MLM', year: 2018 },
        shared: { name: 'Attention', year: 2017 },
        other: { name: 'Undated BERT', year: null },
    },
    entropy: {
        shared: { name: 'Entropy', year: 1948 },
        sameYear: { name: 'Another equation', year: 2017 },
        other: { name: 'Undated Entropy', year: null },
    },
};

test('timeline groups years chronologically and preserves distinct topic/key identities', () => {
    const { dated, undated } = plain(timelineGroups(equations, ['bert', 'entropy', 'unavailable']));
    assert.deepEqual(dated.map(([year]) => year), [1948, 2017, 2018]);
    assert.deepEqual(dated[0][1][0], { topic: 'entropy', key: 'shared', name: 'Entropy' });
    assert.deepEqual(dated[1][1].map(entry => entry.topic), ['bert', 'entropy']);
    assert.deepEqual(undated.map(entry => entry.name), ['Undated BERT', 'Undated Entropy']);
});

test('topic filtering applies to dated and undated entries', () => {
    const { dated, undated } = plain(timelineGroups(equations, ['bert']));
    assert.deepEqual(dated.map(([year]) => year), [2017, 2018]);
    assert.deepEqual(undated.map(entry => entry.topic), ['bert']);
    assert.deepEqual(plain(timelineGroups(equations, ['unavailable'])), { dated: [], undated: [] });
});

test('VAE dimensions change the Gaussian slice and the heatmap has one row per y coordinate', () => {
    const chart = charts['autoencoder/vae_elbo'];
    const [low] = chart.figure(2).data;
    const [high] = chart.figure(10).data;
    assert.equal(low.z.length, low.y.length);
    assert.ok(low.z.every(row => row.length === low.x.length));
    assert.ok(high.z[20][20] < low.z[20][20]);
});

test('attention heads have stable, different patterns with normalized rows', () => {
    const chart = charts['bert/scaled_dot_product_attention'];
    const weights = head => chart.figure(head).data[0].z;
    assert.deepEqual(weights(1), weights(1));
    assert.notDeepEqual(weights(1), weights(2));
    for (let head = 1; head <= 8; head++) {
        for (const row of weights(head)) {
            assert.ok(Math.abs(row.reduce((a, b) => a + b, 0) - 1) < 1e-12);
        }
    }
});
