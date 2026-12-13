import unittest
from unittest.mock import patch

from air_exchange import preview,read_area


def example(area=31.3,stove="gas",bath=1,wc=1):
    return dict(area=area,stove=stove,bath=bath,wc=wc)


def calculate(*rows, **options):
    return preview(dict({"rows":list(rows),"floors":16,"selected":0},**options))


class ExchangeTests(unittest.TestCase):
    def test_book_example_and_grilles(self):
        r=calculate(example(31,"electric"),floors=17)
        self.assertEqual((r["rows"][0]["supply"],r["total"],r["building"],r["valves"]),(93,135,2295,2))
        self.assertEqual([x["flow"] for x in r["terminals"]],[60,50,25])
        self.assertEqual([x["size"] for x in r["terminals"]],["РВ1 175×175","РВП4 190×190","РВ1 125×125"])
        self.assertEqual(r["ducts"][-1]["size"],"800×800")
        self.assertEqual(len(r["ducts"]),19)

    def test_plans(self):
        for rows,expected in [([example()]*13,(2275,36400,39,39)),
                             ([example()]+[example(wc=0)]*9+[dict(example(wc=0),rooms=3)]*3,
                              (1975,31600,27,30))]:
            r=calculate(*rows)
            self.assertEqual(tuple(r[k] for k in ("total","building","grilles","valves")),expected)
            self.assertEqual(r["terminals"][0]["size"],"АЛР-М 200×200")
            self.assertEqual([x["size"] for x in r["ducts"][:2]],["Ø160","Ø140"])
            self.assertEqual(r["ducts"][-1]["flow"],2800)
            previous=0
            for i,duct in enumerate(r["ducts"]):
                lo,hi=(1,1.5) if i<2 else ((.5,1) if i==17 else (2,2.5))
                self.assertLessEqual(lo,duct["speed"])
                self.assertLessEqual(duct["speed"],hi)
                if i>=2:
                    self.assertGreaterEqual(duct["area"],previous)
                    previous=duct["area"]

    def test_extra_requires_explicit_allocation(self):
        r=calculate(example(49.81,"electric"))
        self.assertEqual((r["total"],r["rows"][0]["extra"],r["ducts"]),(149.43,14.43,[]))
        r=calculate(example(49.81,"electric"),boost=True)
        self.assertEqual(r["terminals"][0]["flow"],74.43)
        self.assertEqual(r["ducts"][-1]["flow"],2390.88)
        self.assertEqual(r["ducts"][1]["flow"],75)
        r=calculate(example(200),boost=True)
        self.assertIn("warning",r["terminals"][0])

    def test_tolerance_and_selection(self):
        r=calculate(example(50.000000000000014,wc=0))
        self.assertEqual((r["valves"],r["total"]),(2,150))
        self.assertTrue(r["ducts"])
        self.assertEqual(calculate(example(50.000001,wc=0))["valves"],3)
        r=calculate(example(),example(20,"electric",wc=0),selected=1,floors=1)
        self.assertEqual(r["ducts"][-1]["flow"],110)

    def test_invalid_data(self):
        for row in [example(-1),example(float("inf")),example(True),example(stove="wood"),
                    example(wc=1.2),example(bath=None),None]:
            with self.assertRaises(ValueError):
                calculate(row)
        for kwargs in [dict(rows=[]),dict(floors=0),dict(selected=-1),dict(boost="False")]:
            with self.assertRaises(ValueError):
                calculate(example(),**kwargs)

    def test_read_only_inner_face(self):
        source=dict(suggestedMode="inside",units=4,handles=["7"],boundaryHandle="36",
                    rings=[[[0,0],[4000,0],[4000,3000],[0,3000]]])
        with patch("room_area.capture",return_value=source):
            self.assertEqual(read_area("9"),dict(area=12,handles=["36"],document="9"))
            source["suggestedMode"]="axes"
            with self.assertRaises(ValueError):
                read_area("9")

