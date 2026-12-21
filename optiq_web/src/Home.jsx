import { useEffect, useState } from "react";
import { Sparkline, Stat, useReveal } from "./ui.jsx";

const STEPS = [
  ["01", "Түүхээс суралцана", "Борлуулалтын түүх, баяр ёслол, үнийн өөрчлөлтийг загвар судална."],
  ["02", "Эрэлтийг таамаглана", "Бараа бүрийн ирэх 28 хоногийн эрэлтийг өдөр тутмаар гаргана."],
  ["03", "Захиалгыг тооцно", "Үлдэгдэл, хүргэлтийн хугацаа, аюулгүйн нөөцөд тааруулж хэмжээг гаргана."],
  ["04", "AI тайлбарлана", "Яагаад ийм тоо гарснаа Gemini Монголоор энгийнээр хэлж өгнө."],
];
const FEATURES = [
  ["📈", "Эрэлтийн таамаглал", "XGBoost загвар, энгийн аргаас илүү нарийвчлалтай."],
  ["🧮", "Захиалгын тооцоо", "Хугацааны эрэлт + аюулгүйн нөөц − үлдэгдэл."],
  ["🗂️", "Нөөцийн бүртгэл", "Үлдэгдлээ хадгалж, захиалга ирэхэд бүртгэнэ."],
  ["🚦", "Нэг дор харах", "Аль бараа яаралтай, аль нь хангалттай нь өнгөөр ялгагдана."],
  ["💬", "Монгол тайлбар", "Тоо бүрийг нь баталгаажуулсан AI зөвлөмж."],
  ["🌓", "Шөнийн горим", "Өдөр шөнийн аль ч цагт нүдэнд эвтэйхэн."],
];

const NAV = [["about", "Тухай"], ["problem", "Асуудал"], ["how", "Хэрхэн ажилладаг"], ["demo", "Туршиж үзэх"], ["preview", "Самбар"], ["faq", "Асуулт"]];
const VALUES = [["🔍", "Эрэлтээ мэд", "Борлуулалтын түүх, баяр, үнэ эрэлтэд хэрхэн нөлөөлдгийг загвар олж харна."], ["🎯", "Зөв захиал", "Үлдэгдэл ба хүргэлтийн хугацаанд тохирсон яг хэмжээг тооцно."], ["🌱", "Хаягдлыг бууруул", "Хэт их захиалга, хугацаа дуусах эрсдэлийг багасгана."]];
const WHO = [["🛒", "Хүнсний дэлгүүр", "Өдөр тутмын шинэхэн, богино хугацааны бараатай дэлгүүр."], ["🏬", "Жижиг сүлжээ", "Олон барааг нэг дор хараад аль нь яаралтайг шууд олно."], ["📦", "Агуулахын менежер", "Хэзээ, хэдийг захиалахаа таамгаар биш тооцоогоор шийднэ."]];
const MOCK = [["Талх", 18, 1.2, "urgent", 64, [12, 14, 15, 13, 16, 18, 17, 15, 14, 16]], ["Сүү", 40, 2.6, "order", 38, [20, 22, 21, 24, 23, 25, 22, 24, 26, 25]], ["Өндөг", 96, 6.1, "ok", 0, [14, 13, 15, 14, 16, 15, 14, 13, 15, 14]], ["Алим", 22, 1.8, "urgent", 41, [10, 11, 12, 12, 13, 15, 14, 16, 15, 17]], ["Бяслаг", 130, 9.4, "ok", 0, [9, 8, 10, 9, 9, 10, 8, 9, 10, 9]]];
const MST = { urgent: "Яаралтай", order: "Захиалах", ok: "Хангалттай" };
const FAQ = [
  ["OptiQ юу хийдэг вэ?", "Борлуулалтын түүхээс бараа бүрийн ирэх 28 хоногийн эрэлтийг таамаглаж, үлдэгдэл болон хүргэлтийн хугацаанд тохирсон захиалгын хэмжээг тооцоолж өгнө."],
  ["Ямар өгөгдөл ашигладаг вэ?", "Одоогоор Walmart-ийн нийтэд нээлттэй M5 өгөгдлийг (нэг дэлгүүр, хүнсний 100 бараа) жишээ болгон ашигласан. Бодит дэлгүүрийн өгөгдлөөр загварыг дахин сургаж болно."],
  ["Таамаглал хэр найдвартай вэ?", "M5 өгөгдлийн сүүлийн 28 өдрийн тест дээр алдаа (WAPE) 46.5%-иас 40.75% болж буурсан. Бараа бүрийн өдрийн түвшний таамаглал тул тодорхой хэмжээний алдаа байх нь хэвийн бөгөөд захиалгад аюулгүйн нөөц тооцогддог."],
  ["Gemini ямар үүрэгтэй вэ?", "Зөвхөн тайлбарлана. Захиалгын тоог код бодно, Gemini-ийн бичсэн тоо бүрийг систем тооцоотой тулгаж шалгадаг."],
  ["Миний мэдээлэл аюулгүй юу?", "Нууц үг hash хийгдэж хадгалагдана. Гэхдээ энэ нь сургалтын төсөл тул бодит худалдааны нууц өгөгдөл оруулахгүй байхыг зөвлөж байна."],
  ["Үнэтэй юу?", "Одоогоор үнэгүй. Хичээлийн төслийн хүрээнд бүтээсэн."],
];


export default function Home({ user, open }) {
  useReveal();
  const [open2, setOpen] = useState(0);
  const [prog, setProg] = useState(0);
  const [stock, setStock] = useState(20);
  const [lead, setLead] = useState(3);
  useEffect(() => {
    const on = () => { const h = document.documentElement; setProg((h.scrollTop / Math.max(1, h.scrollHeight - h.clientHeight)) * 100); };
    on(); window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);
  const demand = 12, err = 5;
  const need = demand * lead, safety = 1.65 * err * Math.sqrt(lead);
  const order = Math.max(0, Math.ceil(need + safety - stock));

  return (
    <div className="landing themed home">
      <div className="progress" style={{ width: prog + "%" }} />
      <section className="welcome">
        <div className="blob b1" />
        <div><span className="tag">Тавтай морил</span><h1>Сайн байна уу, <em>{user.name}</em></h1><p>{user.store_name} дэлгүүрийн захиалгын самбар бэлэн. Доороос OptiQ хэрхэн ажилладгийг үзэж, эсвэл шууд самбар руу орно уу.</p></div>
        <button className="l-btn big" onClick={open}>Самбар нээх →</button>
      </section>
      <section id="about" className="l-sec">
        <div className="about">
          <div className="reveal"><span className="tag">Бидний тухай</span><h2>Хүнсний хаягдлыг <em>эхлэлээс нь</em> багасгая</h2><p className="lead">Хаягдал ихэнхдээ худалдан авалтын шатанд, хэт их эсвэл хэт бага захиалснаас эхэлдэг. OptiQ дэлгүүрийн менежерт тооцоололд суурилсан шийдвэр гаргахад нь тусална.</p></div>
          <div className="values">{VALUES.map(([i, t, d]) => <div className="val reveal" key={t}><span>{i}</span><div><h3>{t}</h3><p>{d}</p></div></div>)}</div>
        </div>
      </section>

      <section id="problem" className="l-sec">
        <h2 className="reveal">Хүнсний хаягдал бол <em>том асуудал</em></h2>
        <p className="lead reveal">Дэлгүүр хэт их захиалбал бараа хугацаа дуусч хаягдана, хэт бага захиалбал тавиур хоосорно. Хоёулаа алдагдал.</p>
        <div className="stats">
          <Stat to={1.05} digits={2} suffix=" тэрбум тонн" label="2022 онд дэлхийд хаягдсан хүнс" />
          <Stat to={19} suffix="%" label="Хэрэглэгчид ирэх хүнсний хаягдах хувь" />
          <Stat to={10} prefix="8–" suffix="%" label="Дэлхийн хүлэмжийн хийн ялгарал" sub="хүнсний алдагдал, хаягдлаас" />
          <Stat to={1} prefix="$" suffix=" триллион" label="Хаягдсан хүнсний жилийн үнэ цэн" />
        </div>
        <div className="split reveal">
          <h3>Хаягдал хаана үүсдэг вэ</h3>
          {[["Өрх гэр", 60], ["Хоолны үйлчилгээ", 28], ["Жижиглэн худалдаа", 12]].map(([t, v]) => (
            <div className="hbar" key={t}><span>{t}</span><div><i style={{ "--w": v + "%" }} /></div><b>{v}%</b></div>
          ))}
          <p>Хоолны үйлчилгээ ба жижиглэн худалдаа нийлээд хаягдлын ойролцоогоор 40%. Дэлгүүрийн захиалгыг зөв хийх нь энд шууд нөлөөлнө.</p>
          <small className="src">Эх сурвалж: UNEP Food Waste Index Report 2024</small>
        </div>
      </section>

      <section id="how" className="l-sec">
        <h2 className="reveal">Хэрхэн ажилладаг вэ</h2>
        <div className="steps-l">{STEPS.map(([n, t, d]) => <div className="step-l reveal" key={n}><b>{n}</b><h3>{t}</h3><p>{d}</p></div>)}</div>
      </section>

      <section id="demo" className="l-sec">
        <h2 className="reveal">Өөрөө туршаад үз</h2>
        <p className="lead reveal">Жишээ бараа: өдөрт дунджаар {demand} ширхэг зарагддаг (дүрслэл). Үлдэгдэл ба хүргэлтийг өөрчилж үзээрэй.</p>
        <div className="demo reveal">
          <div className="demo-in">
            <label>Үлдэгдэл: <b>{stock}</b> ширхэг<input type="range" min="0" max="150" value={stock} onChange={(e) => setStock(+e.target.value)} style={{ "--p": (stock / 150) * 100 + "%" }} /></label>
            <label>Хүргэлтийн хугацаа: <b>{lead}</b> хоног<input type="range" min="1" max="14" value={lead} onChange={(e) => setLead(+e.target.value)} style={{ "--p": ((lead - 1) / 13) * 100 + "%" }} /></label>
          </div>
          <div className="demo-out">
            <div className="formula-l"><span>{Math.round(need)}</span><i>+</i><span>{safety.toFixed(0)}</span><i>−</i><span>{stock}</span></div>
            <small>хугацааны эрэлт + аюулгүйн нөөц − үлдэгдэл</small>
            <div className={"result " + (order > 0 ? "go" : "stop")}>{order > 0 ? <>Захиалах: <b>{order}</b> ширхэг</> : <>Захиалах шаардлагагүй</>}</div>
          </div>
        </div>
      </section>

      <section id="preview" className="l-sec">
        <h2 className="reveal">Менежерийн самбар</h2>
        <p className="lead reveal">Бүх барааг нэг дор харж, аль нь яаралтай, аль нь хангалттайг нэг харцаар ялгана. (Жишээ харагдац)</p>
        <div className="browser reveal">
          <div className="bbar"><i /><i /><i /><span>optiq · Бүх бараа</span></div>
          <div className="mock">
            <div className="m-cards"><div className="m-c urgent"><b>25</b><span>Яаралтай</span></div><div className="m-c order"><b>11</b><span>Захиалах</span></div><div className="m-c ok"><b>64</b><span>Хангалттай</span></div></div>
            {MOCK.map(([n, st, cv, s, q, sp]) => (
              <div className="m-row" key={n}>
                <b>{n}</b><span>{st} ш</span>
                <div className="m-bar"><i className={s} style={{ width: Math.min(100, cv * 22) + "%" }} /></div>
                <Sparkline data={sp} w={70} h={22} /><span>{q > 0 ? <b>{q}</b> : "—"}</span><em className={"m-chip " + s}>{MST[s]}</em>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="features" className="l-sec">
        <h2 className="reveal">Боломжууд</h2>
        <div className="feat">{FEATURES.map(([i, t, d]) => <div className="f-card reveal" key={t}><span>{i}</span><h3>{t}</h3><p>{d}</p></div>)}</div>
        <div className="acc reveal">
          <div><small>M5 өгөгдөл дээрх тест (сүүлийн 28 өдөр)</small><h3>Энгийн аргаас илүү нарийвчлалтай</h3></div>
          <div className="acc-bars">
            <div className="hbar"><span>Энгийн арга</span><div><i style={{ "--w": "46.5%" }} /></div><b>46.5%</b></div>
            <div className="hbar best"><span>OptiQ</span><div><i style={{ "--w": "40.75%" }} /></div><b>40.75%</b></div>
            <small>WAPE (алдаа), бага байх тусам сайн</small>
          </div>
        </div>
      </section>

      <section className="l-sec">
        <h2 className="reveal">Хэнд зориулсан бэ</h2>
        <div className="feat">{WHO.map(([i, t, d]) => <div className="f-card reveal" key={t}><span>{i}</span><h3>{t}</h3><p>{d}</p></div>)}</div>
      </section>

      <section id="faq" className="l-sec">
        <h2 className="reveal">Түгээмэл асуулт</h2>
        <div className="faq reveal">
          {FAQ.map(([q, a], i) => (
            <div className={"qa" + (open2 === i ? " open" : "")} key={q}>
              <button onClick={() => setOpen(open2 === i ? -1 : i)}><span>{q}</span><i>+</i></button>
              <div className="qa-body"><p>{a}</p></div>
            </div>
          ))}
        </div>
      </section>

      <section className="l-cta reveal">
        <h2>Эхний захиалгаа тооцоолоод үз</h2>
        <button className="l-btn big" onClick={open}>Самбар руу очих</button>
      </section>
      <a href="#top" className={"to-top" + (prog > 12 ? " show" : "")} onClick={(e) => { e.preventDefault(); window.scrollTo({ top: 0, behavior: "smooth" }); }} aria-label="Дээш">↑</a>
    </div>
  );
}
