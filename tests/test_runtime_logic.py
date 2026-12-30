import unittest, subprocess, json
from pathlib import Path
from cutscene.expr import evaluate, parse_expr


class Runtime(unittest.TestCase):
    def node(self, code):
        script = Path(__file__).resolve().parents[1] / "src/cutscene/runtime/player.js"
        subprocess.run(
            [
                "node",
                "-e",
                "const {evaluate, enter, layout} = require(process.argv[1]);const assert=require('node:assert/strict');"
                + code,
                str(script),
            ],
            check=True,
        )

    def test_consistency(self):
        state = {"x": 2, "name": "中文"}
        for source in [
            "x >= 2 && !false",
            "name == '中文' or false",
            "(x-1) + .5",
            "not true == false",
            "1 != true",
            "'😀' > '汉'",
            "x < '3'",
        ]:
            node = parse_expr(source)
            self.node(
                "assert.equal(evaluate(%s,%s),%s)"
                % tuple(json.dumps(x) for x in (node, state, evaluate(node, state)))
            )

    def test_rewind(self):
        self.node(
            """
        const s={order:0,vars:{x:0},unlockedNodes:{}};
        const step={op:'+=',name:'x',expr:['lit',1]};
        const a={id:'a',on_enter:[step]}, b={id:'b',on_enter:[]};
        enter(s,a);
        enter(s,b,false,[step]);
        assert.equal(s.vars.x,2);
        enter(s,a,true);
        assert.equal(s.vars.x,1);
        assert.equal(s.unlockedNodes.a.varsSnapshot.x,0);
        assert.equal(s.unlockedNodes.b.varsSnapshot.x,2);
        assert.equal(s.unlockedNodes.a.order,3);
        """
        )

    def test_map(self):
        self.node(
            """
        const node=(...ids)=>({choices:ids.map(target=>({target}))});
        const story={start:'a',scenes:{a:node('b','c'),b:node('end'),c:node('d'),d:node('end'),end:node()}};
        const {nodes,edges}=layout(story);
        assert.equal(edges.length,5);
        assert.notEqual(nodes.b.y,nodes.c.y);
        assert(nodes.end.x>nodes.d.x);
        story.scenes.end=node('a');
        assert.equal(layout(story).edges.length,6);
        """
        )
