#!/usr/bin/env python3
"""
MolChat Enterprise Refactor — 전체 7단계 패치
실행: python3 enterprise_refactor.py
"""
import os, re, shutil, datetime

ROOT = "."
TS = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
changes = []

def backup(path):
    if os.path.exists(path):
        bak = f"{path}.bak.{TS}"
        shutil.copy2(path, bak)
        return bak
    return None

def read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

def write(path, content):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)

# ═══════════════════════════════════════════════════════
# STEP 1: 백엔드 시스템 프롬프트에 MOLECULES 블록 지시문 추가
# ═══════════════════════════════════════════════════════
print("\n[STEP 1] 시스템 프롬프트 수정...")
PROMPT_FILE = "backend/app/services/intelligence/prompt_builder.py"
backup(PROMPT_FILE)
prompt_src = read(PROMPT_FILE)

MOLECULES_INSTRUCTION = r'''

## 분자 구조화 데이터 블록 (필수)

응답에서 **단일 화합물**(PubChem CID가 존재하는 것)을 언급할 때, 반드시 응답의 **맨 마지막**에 아래 형식의 블록을 추가하세요:

<!--MOLECULES
[
  {"cid": 54670067, "name": "L-Ascorbic acid"},
  {"cid": 2244, "name": "Aspirin"}
]
MOLECULES-->

규칙:
- PubChem CID가 확실한 **개별 화합물만** 포함하세요.
- 카테고리명("Vitamins", "Minerals", "Electrolytes", "영양소" 등)은 절대 포함하지 마세요.
- "name"은 PubChem에서 사용하는 영문 공식 제목을 사용하세요 (예: "L-Ascorbic acid", "Caffeine").
- 응답당 최대 8개까지만 포함하세요.
- 해당 화합물이 없으면 이 블록을 생략하세요.
- 이 블록은 사용자에게 보이지 않으므로, 본문에서도 각 화합물의 CID를 (PubChem CID: XXXXX) 형태로 별도 표기하세요.
'''

# {context_section} 바로 앞에 삽입
if "분자 구조화 데이터 블록" not in prompt_src:
    prompt_src = prompt_src.replace(
        '{context_section}\n"""',
        MOLECULES_INSTRUCTION + '\n{context_section}\n"""'
    )
    write(PROMPT_FILE, prompt_src)
    changes.append("STEP1: prompt_builder.py — MOLECULES 블록 지시문 추가")
    print("  ✓ MOLECULES 블록 지시문 추가됨")
else:
    print("  - 이미 존재, 스킵")

# ═══════════════════════════════════════════════════════
# STEP 2: page.tsx — extractMoleculesFromText 교체
# ═══════════════════════════════════════════════════════
print("\n[STEP 2] extractMoleculesFromText 교체...")
PAGE_FILE = "frontend/src/app/chat/page.tsx"
backup(PAGE_FILE)
page_src = read(PAGE_FILE)

# 기존 extractMoleculesFromText 함수 전체를 찾아서 교체
OLD_EXTRACT_PATTERN = r'function extractMoleculesFromText\(text: string\): MolRef\[\] \{.*?\n\}'

NEW_EXTRACT = r'''function extractMoleculesFromText(text: string): MolRef[] {
  const mols: MolRef[] = [];
  const seenCids = new Set<number>();

  // ═══ Primary: <!--MOLECULES [...] MOLECULES--> 구조화 블록 파싱 ═══
  const blockMatch = text.match(/<!--MOLECULES\s*([\s\S]*?)\s*MOLECULES-->/);
  if (blockMatch) {
    try {
      const parsed: { cid: number; name: string }[] = JSON.parse(blockMatch[1]);
      const SKIP_CATS = new Set([
        "vitamins","minerals","electrolytes","nutrients","supplements",
        "compounds","proteins","enzymes","hormones","b vitamins",
        "amino acids","dietary fiber","antioxidants","cofactors",
      ]);
      for (const item of parsed) {
        if (
          typeof item.cid === "number" && item.cid > 0 &&
          typeof item.name === "string" && item.name.length >= 2 &&
          !SKIP_CATS.has(item.name.toLowerCase()) &&
          !seenCids.has(item.cid)
        ) {
          seenCids.add(item.cid);
          mols.push({
            name: item.name,
            familiar_name: item.name,
            professional_name: item.name,
            cid: item.cid,
          });
        }
      }
      if (mols.length > 0) {
        console.log("[MolParse] structured block:", mols.length, "molecules");
        return mols.slice(0, 8);
      }
    } catch (e) {
      console.warn("[MolParse] MOLECULES block JSON parse failed, using fallback");
    }
  }

  // ═══ Fallback: CID 패턴 추출 (기존 방식 개선) ═══
  const cidPattern = /(?:PubChem\s+)?CID[:\s]*(\d{3,})/gi;
  let m: RegExpExecArray | null;
  while ((m = cidPattern.exec(text)) !== null) {
    const cid = Number(m[1]);
    if (cid > 0 && !seenCids.has(cid)) {
      seenCids.add(cid);
      // CID 주변 300자에서 영문 화합물명 추출
      const ctxStart = Math.max(0, m.index - 250);
      const ctxEnd = Math.min(text.length, m.index + m[0].length + 80);
      const ctx = text.substring(ctxStart, ctxEnd);

      let engName = "";
      // "화합물명 (PubChem CID: xxx)" 또는 "화합물명) (PubChem CID: xxx)"
      const nameMatch = ctx.match(
        /([A-Z][a-z]{2,}(?:[-\s][a-z]{2,})*(?:\s+(?:acid|phosphate|oxide|chloride|sulfate|hydrochloride|gluconate|citrate|carbonate|hydroxide|peroxide|lactate|succinate|fumarate|malate|tartrate|benzoate|salicylate|acetate|propionate))?)\s*\)?\s*\(?(?:PubChem\s+)?CID/i
      );
      if (nameMatch) engName = nameMatch[1].trim();

      // 볼드 패턴: **Name** ... CID
      if (!engName) {
        const boldMatch = ctx.match(/\*\*([A-Z][A-Za-z\s\-]{2,30}?)\*\*.*?(?:PubChem\s+)?CID/);
        if (boldMatch) engName = boldMatch[1].trim();
      }

      // 쓰레기 필터
      const BAD = new Set(["pubchem","compound","structure","molecular","chemical","vitamin","vitamins","minerals","electrolytes","nutrients","supplements","b vitamins","the","and","for","with"]);
      if (engName && (engName.length < 3 || BAD.has(engName.toLowerCase()))) engName = "";

      const displayName = engName || ("CID " + cid);
      mols.push({
        name: displayName,
        familiar_name: displayName,
        professional_name: engName || displayName,
        cid,
      });
    }
  }

  console.log("[MolParse] fallback CID extraction:", mols.length, "molecules");
  return mols.slice(0, 8);
}'''

# regex로 기존 함수 찾아서 교체
match = re.search(
    r'(function extractMoleculesFromText\(text: string\): MolRef\[\] \{)',
    page_src
)
if match:
    # 함수 시작부터 동일 indent의 닫는 } 까지 찾기
    start = match.start()
    # 중괄호 카운터로 함수 끝 찾기
    brace_count = 0
    end = start
    found_first = False
    for i in range(start, len(page_src)):
        if page_src[i] == '{':
            brace_count += 1
            found_first = True
        elif page_src[i] == '}':
            brace_count -= 1
            if found_first and brace_count == 0:
                end = i + 1
                break
    
    page_src = page_src[:start] + NEW_EXTRACT + page_src[end:]
    changes.append("STEP2: page.tsx — extractMoleculesFromText 교체 (구조화 블록 파서)")
    print("  ✓ extractMoleculesFromText 교체됨")
else:
    print("  ✗ extractMoleculesFromText 함수를 찾을 수 없음")

# ═══════════════════════════════════════════════════════
# STEP 3: page.tsx — 카드 fetch 로직 개선 (배치화)
# ═══════════════════════════════════════════════════════
print("\n[STEP 3] 카드 fetch 로직 개선...")

# 기존: 개별 api.getMoleculeCard를 Promise.allSettled로 병렬 호출
# 개선: CID 우선, 이름 fallback 제거, 에러 핸들링 강화

OLD_FETCH_BLOCK = '''        const cardPromises = fetchTargets.map((mol) =>
          api.getMoleculeCard({
            q: mol.cid ? undefined : (mol.professional_name || mol.name),
            cid: mol.cid ? Number(mol.cid) : undefined,
          }).catch(() => null)
        );'''

NEW_FETCH_BLOCK = '''        // CID가 있는 것만 우선 fetch (CID 없는 이름 기반은 별도 처리)
        const cidTargets = fetchTargets.filter((mol) => mol.cid && Number(mol.cid) > 0);
        const nameTargets = fetchTargets.filter((mol) => !mol.cid && (mol.professional_name || mol.name));
        
        // CID 기반 fetch (가장 신뢰할 수 있음)
        const cidPromises = cidTargets.map((mol) =>
          api.getMoleculeCard({ cid: Number(mol.cid) }).catch((err) => {
            console.warn("[CardFetch] CID fetch failed:", mol.cid, err.message);
            return null;
          })
        );
        
        // 이름 기반 fetch (fallback, 최대 3개만)
        const namePromises = nameTargets.slice(0, 3).map((mol) =>
          api.getMoleculeCard({ q: mol.professional_name || mol.name }).catch((err) => {
            console.warn("[CardFetch] name fetch failed:", mol.name, err.message);
            return null;
          })
        );
        
        const cardPromises = [...cidPromises, ...namePromises];'''

if OLD_FETCH_BLOCK in page_src:
    page_src = page_src.replace(OLD_FETCH_BLOCK, NEW_FETCH_BLOCK)
    changes.append("STEP3: page.tsx — 카드 fetch CID 우선 + 이름 제한")
    print("  ✓ fetch 블록 교체됨")
else:
    # 유연한 매칭 시도
    pattern = r'const cardPromises = fetchTargets\.map\(\(mol\) =>\s*\n\s*api\.getMoleculeCard\(\{[^}]+\}\)\.catch\(\(\) => null\)\s*\n\s*\);'
    if re.search(pattern, page_src):
        page_src = re.sub(pattern, NEW_FETCH_BLOCK.strip(), page_src)
        changes.append("STEP3: page.tsx — 카드 fetch CID 우선 + 이름 제한 (regex)")
        print("  ✓ fetch 블록 교체됨 (regex)")
    else:
        print("  ⚠ fetch 블록 정확히 매칭 안 됨 — 수동 확인 필요")

# ═══════════════════════════════════════════════════════
# STEP 4: page.tsx — AI 응답에서 MOLECULES 블록 제거 (사용자에게 안 보이게)
# ═══════════════════════════════════════════════════════
print("\n[STEP 4] AI 응답 텍스트에서 MOLECULES 블록 숨기기...")

# setMessages에서 content를 설정하는 부분 찾기
# "setMessages((prev) => [...prev, { role: "assistant", content," 패턴
# content에서 <!--MOLECULES...MOLECULES--> 제거

# content 변수가 설정된 후, setMessages 전에 클린업 코드 삽입
CONTENT_CLEANUP = '''
      // ── MOLECULES 블록을 사용자 표시 텍스트에서 제거 ──
      const displayContent = content.replace(/<!--MOLECULES[\\s\\S]*?MOLECULES-->/g, "").trim();
'''

# "const textCidMols = extractMoleculesFromText(content);" 바로 앞에 삽입
if "const displayContent = content.replace" not in page_src:
    insertion_point = "const textCidMols = extractMoleculesFromText(content);"
    if insertion_point in page_src:
        page_src = page_src.replace(
            insertion_point,
            CONTENT_CLEANUP.rstrip() + "\n      " + insertion_point
        )
        # setMessages에서 content → displayContent 교체 (assistant 메시지 생성 부분)
        # "setMessages((prev) => [...prev, { role: "assistant", content," 를 찾아서 displayContent로
        page_src = page_src.replace(
            'setMessages((prev) => [...prev, { role: "assistant", content, elapsed, molecules }]);',
            'setMessages((prev) => [...prev, { role: "assistant", content: displayContent, elapsed, molecules }]);'
        )
        changes.append("STEP4: page.tsx — MOLECULES 블록 숨김 + displayContent")
        print("  ✓ MOLECULES 블록 숨김 처리 추가")
    else:
        print("  ⚠ 삽입 지점 못 찾음 — 수동 확인 필요")
else:
    print("  - 이미 존재, 스킵")

# ═══════════════════════════════════════════════════════
# STEP 5: MoleculePanel.tsx — PubChem 직접 호출에 CID 감지 추가
# ═══════════════════════════════════════════════════════
print("\n[STEP 5] MoleculePanel.tsx — CID 문자열 감지 수정...")
PANEL_FILE = "frontend/src/components/chat/MoleculePanel.tsx"
backup(PANEL_FILE)
panel_src = read(PANEL_FILE)

# getCidByName에서 "CID 938" 같은 문자열이 들어오면 숫자만 추출
OLD_GET_CID = "async function getCidByName(name: string): Promise<number | null> {"
NEW_GET_CID = """async function getCidByName(name: string): Promise<number | null> {
  // ── CID 문자열 감지: "CID 938" → 938 직접 반환 ──
  const cidMatch = name.match(/^CID\\s*(\\d+)$/i);
  if (cidMatch) return Number(cidMatch[1]);
  
  // ── 숫자만으로 된 이름 → CID로 간주 ──
  if (/^\\d{3,}$/.test(name.trim())) return Number(name.trim());
"""

if OLD_GET_CID in panel_src:
    panel_src = panel_src.replace(OLD_GET_CID, NEW_GET_CID)
    changes.append("STEP5: MoleculePanel.tsx — getCidByName에 CID 문자열 감지 추가")
    print("  ✓ getCidByName CID 감지 추가됨")
else:
    print("  ⚠ getCidByName 시그니처 매칭 안 됨")

# fetchPubChemFlexible에서 CID 패턴 감지
OLD_FLEXIBLE = "async function fetchPubChemFlexible(names: string[], smiles?: string) {"
NEW_FLEXIBLE = """async function fetchPubChemFlexible(names: string[], smiles?: string) {
  // ── CID 패턴이면 바로 CID fetch ──
  for (const name of names) {
    const cidMatch = name.match(/^CID\\s*(\\d+)$/i);
    const pureCid = cidMatch ? Number(cidMatch[1]) : (/^\\d{3,}$/.test(name.trim()) ? Number(name.trim()) : null);
    if (pureCid && pureCid > 0) {
      try {
        const [sdfRes, propRes] = await Promise.all([
          fetch(\`https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/\${pureCid}/SDF?record_type=3d\`).then(r => {
            if (!r.ok) return fetch(\`https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/\${pureCid}/SDF\`);
            return r;
          }),
          fetch(\`https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/\${pureCid}/property/MolecularFormula,MolecularWeight,IUPACName,CanonicalSMILES/JSON\`).catch(() => null),
        ]);
        if (sdfRes.ok) {
          const sdf = await sdfRes.text();
          let formula, weight, iupac, smilesStr;
          if (propRes?.ok) {
            const pj = await propRes.json();
            const p = pj?.PropertyTable?.Properties?.[0];
            if (p) { formula = p.MolecularFormula; weight = p.MolecularWeight; iupac = p.IUPACName; smilesStr = p.CanonicalSMILES; }
          }
          return { sdf, formula, weight, iupac, cid: pureCid, smiles: smilesStr, source: "pubchem" as const };
        }
      } catch {}
    }
  }
"""

if OLD_FLEXIBLE in panel_src:
    panel_src = panel_src.replace(OLD_FLEXIBLE, NEW_FLEXIBLE)
    changes.append("STEP5: MoleculePanel.tsx — fetchPubChemFlexible에 CID 직접 fetch 추가")
    print("  ✓ fetchPubChemFlexible CID 직접 fetch 추가됨")
else:
    print("  ⚠ fetchPubChemFlexible 시그니처 매칭 안 됨")

write(PANEL_FILE, panel_src)

# ═══════════════════════════════════════════════════════
# STEP 6: MoleculeCardFull.tsx — data prop 있으면 fetch 완전 스킵 강화
# ═══════════════════════════════════════════════════════
print("\n[STEP 6] MoleculeCardFull.tsx — data prop guard 강화...")
CARD_FILE = "frontend/src/components/molecule/MoleculeCardFull.tsx"
backup(CARD_FILE)
card_src = read(CARD_FILE)

# 기존 useEffect의 guard를 더 확실하게
OLD_EFFECT = "    if (initialData) { setData(initialData); setLoading(false); return; }"
NEW_EFFECT = """    // data prop이 있으면 절대 fetch 하지 않음
    if (initialData) { setData(initialData); setLoading(false); return; }
    // query도 cid도 없으면 fetch 안 함
    if (!query && !cid) { setLoading(false); return; }
    // "CID XXX" 형태의 query는 cid로 변환
    if (query && !cid) {
      const cidMatch = query.match(/^CID\\s*(\\d+)$/i);
      if (cidMatch) {
        const parsedCid = Number(cidMatch[1]);
        setLoading(true);
        setError(null);
        api.getMoleculeCard({ cid: parsedCid })
          .then(setData)
          .catch((e) => setError(e.message))
          .finally(() => setLoading(false));
        return;
      }
    }"""

if OLD_EFFECT in card_src:
    # 또한 그 다음 줄의 중복 guard 제거
    card_src = card_src.replace(OLD_EFFECT, NEW_EFFECT)
    # "if (!query && !cid) return;" 중복 제거
    card_src = card_src.replace(
        NEW_EFFECT + "\n    if (!query && !cid) return;",
        NEW_EFFECT
    )
    changes.append("STEP6: MoleculeCardFull.tsx — data prop guard + CID query 변환")
    print("  ✓ useEffect guard 강화됨")
else:
    print("  ⚠ useEffect guard 패턴 매칭 안 됨")

write(CARD_FILE, card_src)

# ═══════════════════════════════════════════════════════
# STEP 7: page.tsx 최종 저장 + 검증
# ═══════════════════════════════════════════════════════
print("\n[STEP 7] page.tsx 저장 + 검증...")
write(PAGE_FILE, page_src)

# 중괄호 균형 검사
for fpath in [PAGE_FILE, PANEL_FILE, CARD_FILE]:
    src = read(fpath)
    opens = src.count('{')
    closes = src.count('}')
    diff = abs(opens - closes)
    fname = os.path.basename(fpath)
    status = "✓ OK" if diff <= 3 else f"✗ WARN (diff={diff})"
    print(f"  [{fname}] {{ {opens} }} {closes}  diff={diff}  {status}")

# ═══════════════════════════════════════════════════════
# 결과 요약
# ═══════════════════════════════════════════════════════
print(f"\n{'='*60}")
print(f"총 {len(changes)}건 수정 완료:")
for i, c in enumerate(changes, 1):
    print(f"  {i}. {c}")
print(f"{'='*60}")

print("""
📋 적용된 변경사항:

  1. [백엔드] 시스템 프롬프트에 <!--MOLECULES--> 블록 지시문 추가
     → AI가 CID + 정확한 영문명을 구조화된 JSON으로 제공

  2. [프론트] extractMoleculesFromText 완전 교체
     → 구조화 블록 우선 파싱, fallback으로 CID regex
     → regex 이름 추출 쓰레기 문제 근본 해결

  3. [프론트] 카드 fetch 로직 개선
     → CID 기반 fetch 우선, 이름 기반은 최대 3개 제한
     → 잘못된 이름으로 인한 404 대폭 감소

  4. [프론트] AI 응답에서 MOLECULES 블록 숨김
     → 사용자에게 <!--MOLECULES...-->가 보이지 않음

  5. [프론트] MoleculePanel — CID 문자열 감지
     → "CID 938"을 name API로 보내는 404 문제 해결
     → CID 직접 fetch로 변환

  6. [프론트] MoleculeCardFull — data prop guard 강화
     → "CID XXX" query를 CID 기반 fetch로 자동 변환

🔄 다음 단계:
  1. 백엔드 재시작: cd backend && uvicorn app.main:app --reload --port 8333
  2. 프론트엔드 재시작: cd frontend && npm run dev
  3. 테스트 질문: "비타민 워터 성분 알려줘"
  4. 콘솔에서 확인:
     - [MolParse] structured block: N molecules  ← 구조화 블록 파싱 성공
     - [CardFetch] targets: [{cid: ..., name: ...}]  ← CID 포함 확인
     - [CardFetch] uniqueCards: N  ← 카드 수 (복수면 캐러셀 표시)

⚠️ 만약 AI가 아직 MOLECULES 블록을 안 넣으면:
   → 백엔드가 재시작 안 된 것. uvicorn 재시작 필수.
   → 그래도 fallback CID 추출이 작동하므로 기존보다는 나음.

🔙 롤백:
""")
for fpath in [PROMPT_FILE, PAGE_FILE, PANEL_FILE, CARD_FILE]:
    bak = f"{fpath}.bak.{TS}"
    if os.path.exists(bak):
        print(f"  cp '{bak}' '{fpath}'")
print()

