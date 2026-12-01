/* Lekcije — binarna stabla u C# (na srpskom)
   %TREE:<režim>% pravila se zamenjuju isečcima dijagrama sa slajdova deck-a "Stabla — Prvi čas" (slike u fig/). */
'use strict';

const LESSONS = [
  { id: 'hijerarhija', title: 'Redosled i hijerarhija', minutes: 6, html: `
<p class="lead">Neki podaci žive u nizu — jedan element prati drugi. Drugi podaci se <strong>granaju</strong>: jedan element može otvoriti više potomaka. Stablo je struktura za upravo takve podatke.</p>
<figure class="lesson-fig"><img src="fig/hijerarhija-folderi.jpg" alt="Projekat sa podfolderima Slike, Dokumenti (logo.png i uputstvo.pdf) i Program (Program.cs)" loading="lazy" decoding="async"><figcaption>Isti «Projekat» u pregledaču datoteka — grane pokazuju <strong>pripadnost</strong>, ne redosled.</figcaption></figure>
<div class="compare">
  <div class="compare-col"><h4>Redosled</h4><div class="seq">1 → 2 → 3 → 4</div><p>Jedan element prati sledeći. Primeri: niz, spregnuta lista, red.</p></div>
  <div class="compare-col accent"><h4>Hijerarhija</h4><p>Veze pokazuju <strong>pripadnost</strong>, ne redosled.</p></div>
</div>
<h3>Kada biramo stablo?</h3>
<p>Izbor strukture zavisi od <strong>prirode podataka</strong>, <strong>operacija koje najčešće izvršavamo</strong> i njihove cene, <strong>potrošnje memorije</strong> i <strong>jednostavnosti implementacije</strong>. Stablo biramo kada takva organizacija odgovara problemu — npr. kada podaci već jesu hijerarhijski, ili kada želimo bržu pretragu kolekcije.</p>
<div class="callout"><strong>Zapamti:</strong> Oblik stabla opisuje <em>logičke</em> odnose među podacima. U memoriji ga predstavljamo povezanim objektima (na ovom času: objekti i reference), a u određenim slučajevima i nizom.</div>` },

  { id: 'formalna-definicija', title: 'Formalna definicija stabla', minutes: 7, html: `
<p class="lead">Pre nego što kodujemo — precizno šta je stablo, grafički gledano.</p>
<div class="defbox"><strong>Definicija.</strong> Stablo je <em>konačan, neprazan, povezan neusmeren graf bez ciklusa</em>.</div>
<p>Graf čine skup čvorova <em>V</em> i skup grana <em>E</em> koje ih povezuju. Iz definicije slede dve ključne posledice:</p>
<ul>
  <li><strong>|E| = |V| − 1</strong> — za n ≥ 1 čvorova postoji tačno n − 1 grana;</li>
  <li><strong>tačno jedna prosta putanja</strong> između svaka dva čvora — na njoj se nijedan čvor ne ponavlja.</li>
</ul>
<h3>Ukorenjeno stablo</h3>
<p>Kod praktičnih stabala biramo jedan čvor za <strong>koren</strong>. Koren nema roditelja, a svaki drugi čvor ima <strong>tačno jednog roditelja</strong>. Time graf dobija smer: od korena naniže, ka podređenim elementima.</p>
<div class="callout"><strong>Zapamti:</strong> „nema ciklusa“ ⇒ nema kružnih putanja čvor → čvor → … → isti čvor. „povezan“ ⇒ nema odsečenih čvorova. Oba svojstva važe za celo stablo, a ne samo za deo uz neki čvor.</div>` },

  { id: 'cvor-grana-koren', title: 'Čvor, grana, koren', minutes: 5, html: `
<p class="lead">Tri reči koje nose celo gradivo. Pogledaj primer koji ćemo koristiti celog časa:</p>
%TREE:full%
<ul>
  <li><strong>Čvor</strong> — jedan element (ovde: broj). Ovaj crtež ima <strong>5 čvorova</strong>.</li>
  <li><strong>Grana</strong> — veza dva čvora. Ovaj crtež ima <strong>4 grane</strong> (5 čvorova ⇒ |E| = 5 − 1 = 4).</li>
  <li><strong>Koren</strong> — početni čvor, ovde <code>5</code>. Nema roditelja.</li>
</ul>
<p>Svi čvorovi su međusobno povezani i nema kruženja — zato ovo jeste stablo.</p>
<div class="callout"><strong>Provera razumevanja:</strong> Ako znaš broj čvorova stabla, odmah znaš i broj grana — uvek je za jedan manje.</div>` },

  { id: 'veze-roditelj-deca', title: 'Roditelj, deca, brat, predak', minutes: 6, html: `
<p class="lead">Odnosi se čitaju lokalno: stojeći u jednom čvoru, znamo ko nam je roditelj i ko su deca.</p>
%TREE:full%
<table class="tbl">
  <thead><tr><th>Odnos</th><th>Između</th><th>Primer</th></tr></thead>
  <tbody>
    <tr><td>Roditelj ↔ dete</td><td>jedna grana</td><td>roditelj čvora <code>7</code> je <code>9</code>; deca čvora <code>9</code> su <code>4</code> i <code>7</code></td></tr>
    <tr><td>Braća</td><td>isti roditelj</td><td><code>2</code> je brat čvora <code>9</code></td></tr>
    <tr><td>Predak</td><td>bilo koji čvor na putanji od korena</td><td><code>5</code> je predak čvora <code>7</code> (preko <code>9</code>)</td></tr>
    <tr><td>Potomak</td><td>bilo koji čvor u podstablu</td><td><code>4</code> i <code>7</code> su potomci čvora <code>9</code></td></tr>
  </tbody>
</table>
<div class="callout"><strong>Zapamti:</strong> roditelj je uvek <em>tačno jedan</em>; predaka može biti više; braća su samo ona deca koja dele istog roditelja.</div>` },

  { id: 'list-podstablo', title: 'List, podstablo, unutrašnji čvor', minutes: 6, html: `
<p class="lead">Sve što rekurzija radi jeste isti posao na manjem komadu stabla — zato podstablo moramo da razumemo pre koda.</p>
%TREE:subtree9%
<h3>Podstablo</h3>
<p><strong>Podstablo čvora</strong> čine taj čvor i svi njegovi potomci. Podstablo čvora <code>9</code> sadrži <code>9</code>, <code>4</code> i <code>7</code>. To je „isto pitanje, manja struktura“.</p>
%TREE:leaves%
<h3>List</h3>
<p><strong>List</strong> je čvor koji nema nijedno dete. Kod primera: <code>4</code>, <code>7</code> i <code>2</code>. Čvorovi koji nisu listovi su <strong>unutrašnji čvorovi</strong> — ovde <code>5</code> i <code>9</code>.</p>
<div class="callout"><strong>Zapamti:</strong> list = nema dece ni levo ni desno. Praktično: <code>cvor.Levo == null && cvor.Desno == null</code>.</div>` },

  { id: 'dubina-visina', title: 'Dubina i visina', minutes: 7, html: `
<p class="lead">Dva merna pojma: koliko je čvoru daleko do korena (dubina) i koliko je daleko do lista (visina).</p>
%TREE:levels%
<table class="tbl">
  <thead><tr><th>Pojam</th><th>Definicija</th><th>Primer</th></tr></thead>
  <tbody>
    <tr><td>Nivo</td><td>red na kom čvor stoji (koren je nivo 0)</td><td>5 → nivo 0; 9 i 2 → nivo 1; 4 i 7 → nivo 2</td></tr>
    <tr><td><strong>Dubina</strong> čvora</td><td>broj <em>grana</em> na putanji od korena do tog čvora</td><td>čvor 2: dubina 1</td></tr>
    <tr><td><strong>Visina</strong> čvora</td><td>najveći broj grana od tog čvora do nekog njegovog lista</td><td>čvor 2: visina 0 (on je list)</td></tr>
    <tr><td><strong>Visina stabla</strong></td><td>visina korena</td><td><strong>2</strong> (brojimo grane)</td></tr>
  </tbody>
</table>
<div class="callout"><strong>Pazi:</strong> dubina se meri <em>od korena naniže</em>, visina <em>od čvora naniže do lista</em>. Oboje broji grane, ne čvorove — visina ovog stabla je 2 grane (3 nivoa).</div>` },

  { id: 'binarno-stablo', title: 'Binarno stablo', minutes: 5, html: `
<p class="lead">Posebna, najčešća vrsta stabla: svaki čvor ima <strong>najviše dvoje dece</strong> — i levo i desno dete imaju fiksirano mesto.</p>
<figure class="lesson-fig">
<svg viewBox="0 0 660 196" role="img" aria-label="Četiri slučaja deteta u binarnom stablu: bez dece, samo levo, samo desno, oba deteta">
  <line class="fig-edge null-edge" x1="86" y1="52" x2="46" y2="98"/><line class="fig-edge null-edge" x1="86" y1="52" x2="126" y2="98"/>
  <circle class="fig-node" cx="86" cy="36" r="17"/><text class="fig-text" x="86" y="41.5">5</text>
  <circle class="fig-null" cx="46" cy="108" r="11"/><text class="fig-null-text" x="46" y="111.5">∅</text>
  <circle class="fig-null" cx="126" cy="108" r="11"/><text class="fig-null-text" x="126" y="111.5">∅</text>
  <text class="fig-note" x="86" y="156" text-anchor="middle">Bez dece</text>

  <line class="fig-edge" x1="251" y1="52" x2="211" y2="98"/><line class="fig-edge null-edge" x1="251" y1="52" x2="291" y2="98"/>
  <circle class="fig-node" cx="251" cy="36" r="17"/><text class="fig-text" x="251" y="41.5">5</text>
  <circle class="fig-node hot" cx="211" cy="108" r="15"/><text class="fig-text" x="211" y="113.5">9</text>
  <circle class="fig-null" cx="291" cy="108" r="11"/><text class="fig-null-text" x="291" y="111.5">∅</text>
  <text class="fig-note" x="251" y="156" text-anchor="middle">Samo levo</text>

  <line class="fig-edge null-edge" x1="416" y1="52" x2="376" y2="98"/><line class="fig-edge" x1="416" y1="52" x2="456" y2="98"/>
  <circle class="fig-node" cx="416" cy="36" r="17"/><text class="fig-text" x="416" y="41.5">5</text>
  <circle class="fig-null" cx="376" cy="108" r="11"/><text class="fig-null-text" x="376" y="111.5">∅</text>
  <circle class="fig-node hot" cx="456" cy="108" r="15"/><text class="fig-text" x="456" y="113.5">2</text>
  <text class="fig-note" x="416" y="156" text-anchor="middle">Samo desno</text>

  <line class="fig-edge" x1="581" y1="52" x2="541" y2="98"/><line class="fig-edge" x1="581" y1="52" x2="621" y2="98"/>
  <circle class="fig-node" cx="581" cy="36" r="17"/><text class="fig-text" x="581" y="41.5">5</text>
  <circle class="fig-node hot" cx="541" cy="108" r="15"/><text class="fig-text" x="541" y="113.5">9</text>
  <circle class="fig-node hot" cx="621" cy="108" r="15"/><text class="fig-text" x="621" y="113.5">2</text>
  <text class="fig-note" x="581" y="156" text-anchor="middle">Oba deteta</text>
</svg>
<figcaption>Četiri moguća slučaja svakog čvora: isprekidani prazni krug je <code>null</code> — dete ne postoji.</figcaption>
</figure>
<p>Razlikujemo levo i desno dete: <code>9</code> je levo, <code>2</code> desno dete korena; zamena nije isto stablo. Za četiri moguća slučaja svakog pojedinačnog čvora.</p>
<h3>Obično binarno stablo i stablo pretrage</h3>
<p>U <strong>običnom</strong> binarnom stablu vrednosti mogu biti u <em>bilo kom poretku</em>. <strong>Stablo pretrage</strong> je posebna vrsta sa dodatnim pravilom o poretku vrednosti — o njemu kasnije.</p>
<div class="callout"><strong>Zapamti:</strong> „najviše dvoje“ znači 0, 1 ili 2 — nikad 3. I „levo/desno“ su dva različita slota, ne samo „prvo/drugo“ dete.</div>` },

  { id: 'null-mesto', title: 'null znači „dete ne postoji“', minutes: 5, html: `
<p class="lead">U C# povezanoj reprezentaciji, prazno mesto za dete pišemo kao <code>null</code> — odsustvo reference, ne čvor sa broj 0.</p>
<div class="compare">
  <div class="compare-col"><h4>Cvor 5, levo dete 9</h4><code class="inline">koren.Levo != null<br>koren.Desno == null</code><p>Desno dete <strong>ne postoji</strong> — pokazivač je prazan.</p></div>
  <div class="compare-col accent"><h4>Čvor sa vrednošću 0</h4><code class="inline">koren.Levo = new Cvor(0);</code><p>Taj čvor <strong>postoji</strong>. 0 je potpuno vredna vrednost; <code>null</code> je odsustvo objekta.</p></div>
</div>
<h3>Zašto je ovo važno</h3>
<p>Svaki pristup detetu mora da zna da li ono postoji. Pristup preko <code>null</code> reference (npr. <code>koren.Levo.Vrednost</code> kad je <code>Levo == null</code>) u C# baca <code>NullReferenceException</code> — najčešća greška pri radu sa stablima.</p>
<div class="callout"><strong>Zapamti:</strong> <code>Cvor?</code> — upitnik u deklaraciji znači „ova referenca sme biti null“. Tip polja <code>Levo</code> i <code>Desno</code> jeste <code>Cvor?</code>.</div>` },

  { id: 'cvor-klasa', title: 'Klasa Cvor u C#', minutes: 6, html: `
<p class="lead">Jedan čvor kao objekat. Ova klasa je već pripremljena i koristićemo je u svim zadacima.</p>
<pre class="code"><span class="ln">1</span> class Cvor
<span class="ln">2</span> {
<span class="ln">3</span>     public int Vrednost;   <span class="cm">// podatak u čvoru</span>
<span class="ln">4</span>     public Cvor? Levo;     <span class="cm">// veza ka levom detetu</span>
<span class="ln">5</span>     public Cvor? Desno;    <span class="cm">// veza ka desnom detetu</span>
<span class="ln">6</span>
<span class="ln">7</span>     public Cvor(int vrednost)
<span class="ln">8</span>     {
<span class="ln">9</span>         Vrednost = vrednost;
<span class="ln">10</span>        Levo = null;
<span class="ln">11</span>        Desno = null;
<span class="ln">12</span>    }
<span class="ln">13</span> }</pre>
<ul>
  <li><strong>Red 3</strong> — podatak koji čvor čuva (ovde <code>int</code>).</li>
  <li><strong>Redovi 4–5</strong> — veze ka deci; <code>?</code> znači da smeju biti <code>null</code>.</li>
  <li><strong>Redovi 7–12</strong> — konstruktor: postavlja vrednost, a veze ostavlja praznim.</li>
</ul>
<div class="callout"><strong>Zapamti:</strong> <code>class Cvor</code> je šablon (opis) jednog čvora. Stablo nastaje kada više takvih objekata povežemo dodelama.</div>` },

  { id: 'new-referenca', title: 'new i reference', minutes: 6, html: `
<p class="lead"><code>new</code> pravi objekat u memoriji. Promenljiva nikada ne „sadrži“ objekat — ona čuva <strong>referencu</strong> (adresu) do njega.</p>
<figure class="lesson-fig"><img src="fig/nova-referenca-memorija.jpg" alt="Pet objekata u memoriji povezano amber strelicama; isprekidani prazni kvadrat pored korena predstavlja null slot" loading="lazy" decoding="async"><figcaption>U memoriji: objekti su odvojeni jedni od drugih, a strelice čuvaju <strong>adresu</strong> deteta. Isprekidani slot je <code>null</code> — odsustvo deteta.</figcaption></figure>
<pre class="code"><span class="ln">1</span> Cvor koren = new Cvor(5);</pre>
<table class="tbl">
  <thead><tr><th>Promenljiva</th><th>Levo</th><th>Vrednost</th><th>Desno</th></tr></thead>
  <tbody><tr><td><code>koren</code> (referenca)</td><td><code>null</code></td><td><code>5</code></td><td><code>null</code></td></tr></tbody>
</table>
<p>Jedan objekat u memoriji — još nema dece. Veza se pravi dodelom:</p>
<pre class="code"><span class="ln">1</span> Cvor koren = new Cvor(5);
<span class="ln">2</span> koren.Levo  = new Cvor(9);
<span class="ln">3</span> koren.Desno = new Cvor(2);</pre>
<p>Dodela u <code>koren.Levo</code> čuva <em>vezu do novog objekta</em> — od tog trenutka <code>koren.Levo</code> „pokazuje“ na čvor <code>9</code>.</p>
<div class="callout"><strong>Zapamti:</strong> referenca može pokazivati i u prazno (<code>null</code>) i u objekat; kopiranje reference ne kopira objekat — dve promenljive tada pokazuju isti čvor.</div>` },

  { id: 'sastavljanje', title: 'Sastavljanje stabla', minutes: 8, html: `
<p class="lead">Zadatak 1 (5 minuta samostalno): u <code>Main</code> napravi stablo sa slike i ispiši vrednost <strong>desnog deteta čvora 9</strong>. Koren je 5; veze moraju odgovarati crtežu.</p>
%TREE:full%
<h3>Algoritam i pseudokod</h3>
<ol>
  <li>Najpre pravimo koren.</li>
  <li>Dete povezujemo tek kada roditelj postoji.</li>
  <li>Do traženog čvora pratimo veze od korena.</li>
</ol>
<pre class="code">koren ← NOVI_ČVOR(5)
koren.levo ← NOVI_ČVOR(9)
koren.desno ← NOVI_ČVOR(2)
koren.levo.levo ← NOVI_ČVOR(4)
koren.levo.desno ← NOVI_ČVOR(7)
ISPIŠI koren.levo.desno.vrednost</pre>
<h3>Rešenje u C#</h3>
<pre class="code"><span class="ln">1</span> Cvor koren = new Cvor(5);
<span class="ln">2</span> koren.Levo = new Cvor(9);
<span class="ln">3</span> koren.Desno = new Cvor(2);
<span class="ln">4</span> koren.Levo.Levo = new Cvor(4);
<span class="ln">5</span> koren.Levo.Desno = new Cvor(7);
<span class="ln">6</span>
<span class="ln">7</span> Console.WriteLine(koren.Levo.Desno.Vrednost); <span class="cm">// 7</span></pre>
<div class="callout"><strong>Ispis: 7.</strong> Redosled je bitan: linija 4 dodeljuje dete u <code>koren.Levo</code> — to je dozvoljeno tek posle linije 2, jer <code>koren.Levo</code> mora postojati da bismo mu dodelili polje.</div>` },

  { id: 'putanja', title: 'Čitanje putanje kroz objekat', minutes: 5, html: `
<p class="lead">Izraz <code>koren.Levo.Desno.Vrednost</code> čita se <em>sleva nadesno</em>, veza po veza:</p>
%TREE:path%
<pre class="code">koren.Levo.Desno.Vrednost
<span class="cm">// koren → 5
// koren.Levo → 9
// koren.Levo.Desno → 7
// koren.Levo.Desno.Vrednost → 7</span></pre>
<h3>Algoritamski korak</h3>
<p>Do traženog čvora stižemo <strong>uvek od korena</strong>, prateći veze. Ne postoji „direktan“ pristup — sve je putanja kroz reference, i svaka karika mora da postoji.</p>
<div class="callout"><strong>Greška:</strong> ako je <code>koren.Levo</code> <code>null</code>, izraz <code>koren.Levo.Desno</code> baca <code>NullReferenceException</code> — zato uvek znaš <em>zašto</em> svaka karika postoji.</div>` },

  { id: 'rekurzija', title: 'Rekurzija na podstablu', minutes: 9, html: `
<p class="lead">Ključna ideja celog časa: prepoznaj da je <strong>podstablo manje stablo istog oblika</strong>, pa isti postupak primeni na njega.</p>
%TREE:subtree9%
<p>„Celo stablo“ i „levo podstablo“ traže isti odgovor — samo na manjoj strukturi. Zato je rekurzija prirodan alat za stabla.</p>
<h3>Uslov zaustavljanja</h3>
<ol>
  <li><strong>Provera:</strong> postoji li čvor? (bazni slučaj: <code>null</code> — prazno podstablo)</li>
  <li><strong>Pozivi:</strong> primeni istu funkciju na <em>levo</em> i <em>desno</em> podstablo.</li>
  <li><strong>Vraćanje:</strong> kombinuj rezultate i vrati ih pozivaču.</li>
</ol>
<p>Do praznog podstabla dolazimo upravo preko dece — listovi su vrata ka baznom slučaju.</p>
%TREE:rekurzija%
<h3>Pozivi se i vraćaju</h3>
<p>Kružići nose podatak; brojevi uz krugove računaju čvorove podstabla. Listovi vraćaju 1; čvor 9 dobija <code>1 + 1 + 1 = 3</code>; koren dobija <code>1 + 3 + 1 = 5</code>.</p>
<div class="callout"><strong>Zapamti tri koraka:</strong> proveri (null?) → pozovi decu → vrati rezultat. Ako preskočiš prvi korak, rekurzija nikad ne staje.</div>` },

  { id: 'broj-cvorova', title: 'Zadatak: BrojCvorova', minutes: 8, html: `
<p class="lead">Zadatak 2 (5 minuta samostalno): napiši <code>static int BrojCvorova(Cvor? cvor)</code> koja vraća broj svih čvorova u podstablu. Pozovi je za koren celog stabla.</p>
%TREE:rekurzija-broj%
<p>Za dato stablo rezultat je <strong>5</strong>. Za prazno stablo <strong>0</strong>. Za samo jedan čvor <strong>1</strong>.</p>
<h3>Algoritam</h3>
<ol>
  <li>Prazno podstablo ima 0 čvorova.</li>
  <li>Brojimo celo levo i celo desno podstablo.</li>
  <li>Dodajemo 1 za tekući čvor.</li>
</ol>
<pre class="code">FUNKCIJA BROJ(cvor)
  AKO cvor = PRAZNO
    VRATI 0
  levo ← BROJ(cvor.levo)
  desno ← BROJ(cvor.desno)
  VRATI 1 + levo + desno   <span class="cm">// 1 + 3 + 1 = 5</span></pre>
<h3>Rešenje u C#</h3>
<pre class="code"><span class="ln">1</span> static int BrojCvorova(Cvor? cvor)
<span class="ln">2</span> {
<span class="ln">3</span>     if (cvor == null)
<span class="ln">4</span>         return 0;
<span class="ln">5</span>
<span class="ln">6</span>     int levo = BrojCvorova(cvor.Levo);
<span class="ln">7</span>     int desno = BrojCvorova(cvor.Desno);
<span class="ln">8</span>     return 1 + levo + desno;
<span class="ln">9</span> }
<span class="ln">10</span>
<span class="ln">11</span> Console.WriteLine(BrojCvorova(koren));   <span class="cm">// 5</span></pre>
<div class="callout"><strong>Zapamti:</strong> svaki čvor se poseti tačno jednom. Parametar je <code>Cvor?</code> upravo zato što su listovi roditelji praznih podstabala — rekurzija se spušta u <code>null</code> i tad staje.</div>` },

  { id: 'zbir', title: 'Zadatak: Zbir vrednosti', minutes: 6, html: `
<p class="lead">Zadatak 3 (5 minuta samostalno): napiši metodu <code>Zbir(Cvor? cvor)</code> koja vraća zbir vrednosti svih čvorova. Iskoristi prethodnu ideju.</p>
<p>Za dato stablo rezultat je <strong>27</strong> (5 + 9 + 2 + 4 + 7). Za prazno stablo <strong>0</strong>. Za jedan čvor sa vrednošću 8 rezultat je <strong>8</strong>.</p>
<h3>Algoritam</h3>
<ol>
  <li>Prazno podstablo ima zbir 0.</li>
  <li>Računamo zbir levog i desnog podstabla.</li>
  <li>Dodajemo vrednost tekućeg čvora.</li>
</ol>
<pre class="code">FUNKCIJA ZBIR(cvor)
  AKO cvor = PRAZNO
    VRATI 0
  levo ← ZBIR(cvor.levo)
  desno ← ZBIR(cvor.desno)
  VRATI cvor.vrednost + levo + desno   <span class="cm">// 5 + 20 + 2 = 27</span></pre>
<h3>Rešenje u C#</h3>
<pre class="code"><span class="ln">1</span> static int Zbir(Cvor? cvor)
<span class="ln">2</span> {
<span class="ln">3</span>     if (cvor == null)
<span class="ln">4</span>         return 0;
<span class="ln">5</span>
<span class="ln">6</span>     int levo = Zbir(cvor.Levo);
<span class="ln">7</span>     int desno = Zbir(cvor.Desno);
<span class="ln">8</span>     return cvor.Vrednost + levo + desno;
<span class="ln">9</span> }
<span class="ln">10</span>
<span class="ln">11</span> Console.WriteLine(Zbir(koren));   <span class="cm">// 27</span></pre>
<div class="callout"><strong>Zapamti:</strong> od <code>BrojCvorova</code> do <code>Zbir</code> menja se <em>samo</em> sabirak: umesto <code>1</code> pišemo <code>cvor.Vrednost</code>. To je moć obrasca — kostur ostaje isti.</div>` },

  { id: 'broj-listova', title: 'Zadatak: BrojListova', minutes: 7, html: `
<p class="lead">Zadatak 4 (4 minuta samostalno): napiši <code>BrojListova(Cvor? cvor)</code> koja vraća broj listova u podstablu. Podsetnik: list nema nijedno dete.</p>
<p>Za dato stablo rezultat je <strong>3</strong> (listovi 4, 7 i 2). Za prazno stablo <strong>0</strong>. Stablo sa jednim čvorom ima <strong>1</strong> list.</p>
<h3>Algoritam</h3>
<ol>
  <li>Prazno podstablo doprinosi sa 0.</li>
  <li>Postojeći čvor bez dece doprinosi sa 1.</li>
  <li>Ostali čvorovi preuzimaju zbir iz podstabala.</li>
</ol>
<pre class="code">FUNKCIJA LISTOVI(cvor)
  AKO cvor = PRAZNO
    VRATI 0
  AKO oba deteta ne postoje
    VRATI 1
  VRATI LISTOVI(cvor.levo) + LISTOVI(cvor.desno)
<span class="cm">// levo 2 lista + desno 1 list = 3</span></pre>
<h3>Rešenje u C#</h3>
<pre class="code"><span class="ln">1</span> static int BrojListova(Cvor? cvor)
<span class="ln">2</span> {
<span class="ln">3</span>     if (cvor == null)
<span class="ln">4</span>         return 0;
<span class="ln">5</span>     if (cvor.Levo == null &amp;&amp; cvor.Desno == null)
<span class="ln">6</span>         return 1;
<span class="ln">7</span>
<span class="ln">8</span>     int levo = BrojListova(cvor.Levo);
<span class="ln">9</span>     int desno = BrojListova(cvor.Desno);
<span class="ln">10</span>    return levo + desno;
<span class="ln">11</span> }
<span class="ln">12</span>
<span class="ln">13</span> Console.WriteLine(BrojListova(koren));   <span class="cm">// 3</span></pre>
<div class="callout"><strong>Zapamti:</strong> list = <code>Levo == null &amp;&amp; Desno == null</code>. Redosled provera je: prvo <code>null</code> (da ne bi pali u prazan čvor), pa list, pa rekurzivno sabiranje.</div>` },

  { id: 'stablo-pretrage', title: 'Uvod u stablo pretrage', minutes: 5, html: `
<p class="lead">Obično binarno stablo dozvoljava da vrednosti budu u bilo kom poretku. <strong>Stablo pretrage</strong> uvodi dodatno <em>pravilo o poretku vrednosti</em> — i time postaje struktura za brzu pretragu.</p>
<div class="compare">
  <div class="compare-col"><h4>Obično binarno stablo</h4><p>Vrednosti mogu biti u bilo kom poretku. Pogodno za hijerarhije u kojima poredak nije bitan.</p></div>
  <div class="compare-col accent"><h4>Stablo pretrage</h4><p>Dodatno pravilo: sve u levom podstablu manje, sve u desnom veće od čvora. Pretraga, dodavanje i brisanje kolekcije postaju sistematski — spuštamo se od korena birajući stranu.</p></div>
</div>
<p>Sličan princip važi i za <strong>trie</strong> — stablo koje organizuje reči prema njihovim zajedničkim počecima (koristi se npr. u proveri pravopisa).</p>
<div class="callout"><strong>Zapamti:</strong> stablo pretrage nije nova klasa podataka — to je binarno stablo sa dogovorenim pravilom poretka. Njegov kôd iz ove lekcije (klasa <code>Cvor</code>, rekurzija) ostaje isti; menja se samo <em>gde</em> ubacujemo novi čvor.</div>` },

  { id: 'primena', title: 'Primene i algoritamski značaj', minutes: 6, html: `
<p class="lead">Zašto sve ovo? Stabla su svuda — od datotečnih sistema do baza podataka.</p>
<figure class="lesson-fig"><img src="fig/primena-stabla.jpg" alt="Drvo čije su grane: pregledač datoteka, pretraga dokumenta, baza podataka i mrežni graf" loading="lazy" decoding="async"><figcaption>Pregledač datoteka, pretraga, indeksi baza podataka i mrežni grafovi — stabla rade u pozadini svuda.</figcaption></figure>
<h3>Hijerarhijski podaci</h3>
<p>Stablo čuva odnose pripadnosti: organizaciju direktorijuma i datoteka, strukturu dokumenta, raspored elemenata u meniju. Tu poredak nema ulogu — bitna je granačka struktura.</p>
<h3>Kolekcije za pretragu</h3>
<p>Stabla organizuju kolekcije radi <strong>pretrage, dodavanja i brisanja</strong> elemenata: stablo pretrage uvodi pravilo o poretku vrednosti, trie organizuje reči prema zajedničkim počecima. Koriste se u <strong>proveri pravopisa</strong>, <strong>indeksima baza podataka</strong> i <strong>mrežnom rutiranju</strong>.</p>
<h3>Cena operacija</h3>
<div class="defbox"><strong>Ključna činjenica.</strong> Brzina operacija zavisi od organizacije i <em>visine</em> stabla — ne samo od broja elemenata. Što je stablo „plitkije“, to su putanje od korena kraće.</div>
<p>I rekurzija koju smo vežbali jeste isti princip: podstablo kao manji primer istog problema — osnova skoro svih algoritama nad stablima.</p>
<div class="callout"><strong>Zatvaranje kruga:</strong> počeli smo pitanjem „koja struktura odgovara podacima?“. Odgovor: hijerarhija → stablo; poredak → stablo pretrage; reči → trie. Sledeći uobičajeni korak: obilascii stabla (DFS/BFS) i balansiranje.</div>` },
];

const LESSON_INDEX = Object.fromEntries(LESSONS.map(l => [l.id, l]));
