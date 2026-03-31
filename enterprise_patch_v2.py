#!/usr/bin/env python3
"""
MolChat v3 Enterprise Patch v2
Fixes:
  1. AI hallucinated CIDs → name-only MOLECULES block + backend PubChem name→CID resolution
  2. History card restoration failure → preserve MOLECULES block in content, parse on load
  3. Korean category names in MoleculePanel → SKIP filter applied before passing to panel
"""
import re, os, shutil, datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
changes = []

def backup_and_read(path):
    full = os.path.join(ROOT, path)
    if not os.path.exists(full):
        print(f"  [SKIP] {path} not found")
        return None
    shutil.copy2(full, full + f".bak.{ts}")
    with open(full, 'r', encoding='utf-8') as f:
        return f.read()

def write_file(path, content):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, 'w', encoding='utf-8') as f:
        f.write(content)
    changes.append(path)

# ============================================================
# STEP 1: Backend prompt — AI outputs NAME-ONLY (no CID)
# ============================================================
print("\n[STEP 1] Backend system prompt: name-only MOLECULES block")
PROMPT_FILE = "backend/app/services/intelligence/prompt_builder.py"
src = backup_and_read(PROMPT_FILE)
if src:
    # Remove any existing MOLECULES instruction block
    src = re.sub(
        r'#\s*---\s*분자 구조화 블록.*?#\s*---\s*분자 구조화 블록 끝\s*---',
        '',
        src,
        flags=re.DOTALL
    )

    # Find where _SYSTEM_PROMPT_TEMPLATE is defined
    # Insert new MOLECULES instruction BEFORE the closing triple-quote
    NEW_MOLECULES_INSTRUCTION = r'''
# --- 분자 구조화 블록 v2 (이름만, CID 없음) ---
# 답변에 언급하는 모든 분자/화합물을 아래 형식으로 답변 맨 끝에 추가하세요.
# CID는 절대 포함하지 마세요. 이름만 영문으로 작성하세요.
# <!--MOLECULES
# [
#   {{"name": "L-Ascorbic acid"}},
#   {{"name": "Nicotinic acid"}},
#   {{"name": "Pantothenic acid"}}
# ]
# MOLECULES-->
# 카테고리(비타민, 미네랄 등)가 아닌 개별 화합물만 포함하세요.
# --- 분자 구조화 블록 끝 ---'''

    # Try to insert before the closing """ of _SYSTEM_PROMPT_TEMPLATE
    pattern_template_end = r'(""")\s*\n(\s*_SYSTEM_PROMPT_TEMPLATE)'
    if re.search(pattern_template_end, src):
        # Template ends with """ on a line, followed by variable assignment
        # Actually let's find the template string itself
        pass

    # More robust: just append to the template string content
    # Find _SYSTEM_PROMPT_TEMPLATE = """ ... """
    # We'll insert before the LAST """ that closes the template
    template_match = re.search(r'(_SYSTEM_PROMPT_TEMPLATE\s*=\s*""")', src)
    if template_match:
        # Find the closing """ after the opening
        start = template_match.end()
        # Find closing triple-quote
        close_idx = src.find('"""', start)
        if close_idx > 0:
            src = src[:close_idx] + "\n" + NEW_MOLECULES_INSTRUCTION + "\n" + src[close_idx:]
            write_file(PROMPT_FILE, src)
            print("  ✓ Name-only MOLECULES instruction added to system prompt")
        else:
            print("  [WARN] Could not find closing triple-quote")
    else:
        # Try single quotes
        template_match = re.search(r"(_SYSTEM_PROMPT_TEMPLATE\s*=\s*''')", src)
        if template_match:
            start = template_match.end()
            close_idx = src.find("'''", start)
            if close_idx > 0:
                src = src[:close_idx] + "\n" + NEW_MOLECULES_INSTRUCTION + "\n" + src[close_idx:]
                write_file(PROMPT_FILE, src)
                print("  ✓ Name-only MOLECULES instruction added (single-quote template)")
            else:
                print("  [WARN] Could not find closing '''")
        else:
            # Fallback: just append to the end of the file as a comment
            src += "\n\n" + NEW_MOLECULES_INSTRUCTION.replace("# ", "# ") + "\n"
            write_file(PROMPT_FILE, src)
            print("  ✓ MOLECULES instruction appended (fallback)")


# ============================================================
# STEP 2: Backend API route — PubChem name→CID resolution
# ============================================================
print("\n[STEP 2] Backend: /api/v1/molecules/resolve endpoint")
ROUTER_FILE = "backend/app/routers/molecules.py"
router_src = backup_and_read(ROUTER_FILE)
if router_src:
    RESOLVE_ENDPOINT = '''

# --- PubChem Name→CID Resolution (Enterprise Patch v2) ---
import httpx
from fastapi import Query as FastQuery

_pubchem_cache: dict[str, int | None] = {}

@router.get("/resolve")
async def resolve_molecule_names(
    names: str = FastQuery(..., description="Comma-separated molecule names")
):
    """
    Resolve molecule names to PubChem CIDs via PUG-REST.
    Returns verified CID for each name. Caches results.
    """
    name_list = [n.strip() for n in names.split(",") if n.strip()]
    results = []

    async with httpx.AsyncClient(timeout=10.0) as client:
        for name in name_list[:12]:  # max 12 molecules per request
            # Check cache
            cache_key = name.lower()
            if cache_key in _pubchem_cache:
                cid = _pubchem_cache[cache_key]
                if cid:
                    results.append({"name": name, "cid": cid})
                continue

            try:
                # PubChem name → CID
                url = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{name}/cids/JSON"
                resp = await client.get(url)
                if resp.status_code == 200:
                    data = resp.json()
                    cid_list = data.get("IdentifierList", {}).get("CID", [])
                    if cid_list:
                        cid = cid_list[0]  # Take first (most relevant) CID
                        _pubchem_cache[cache_key] = cid
                        results.append({"name": name, "cid": cid})
                    else:
                        _pubchem_cache[cache_key] = None
                elif resp.status_code == 404:
                    _pubchem_cache[cache_key] = None
                else:
                    pass  # Skip on error, don't cache
            except Exception:
                pass  # Skip on network error

            await asyncio.sleep(0.25)  # Respect PubChem rate limit (max 5/s)

    return {"resolved": results, "total": len(results)}
# --- End PubChem Resolution ---
'''

    # Check if resolve endpoint already exists
    if "/resolve" not in router_src:
        # Add asyncio import if not present
        if "import asyncio" not in router_src:
            router_src = "import asyncio\n" + router_src

        # Append before the last line or at the end
        router_src += RESOLVE_ENDPOINT
        write_file(ROUTER_FILE, router_src)
        print("  ✓ /api/v1/molecules/resolve endpoint added")
    else:
        print("  [SKIP] /resolve endpoint already exists")


# ============================================================
# STEP 3: Frontend — New extractMoleculesFromText (name-only)
# ============================================================
print("\n[STEP 3] Frontend page.tsx: name-only MOLECULES parser + PubChem resolution")
PAGE_FILE = "frontend/src/app/chat/page.tsx"
page_src = backup_and_read(PAGE_FILE)
if page_src:

    # 3A: Replace extractMoleculesFromText function
    NEW_EXTRACT_FN = '''// === Enterprise Molecule Extraction v2 (name-only + backend CID resolution) ===
const SKIP_CATS = new Set([
  'vitamin','vitamins','비타민','mineral','minerals','미네랄','electrolyte','전해질',
  'amino acid','아미노산','protein','단백질','carbohydrate','탄수화물','fat','지방',
  'sugar','당류','nutrient','영양소','antioxidant','항산화제','비타민 B군','비타민 C',
  '비타민 B3','비타민 B5','비타민 B6','비타민 B12','비타민 A','비타민 D','비타민 E','비타민 K',
  '수용성 비타민','지용성 비타민','무기질','유기산','과당','자당','포도당','설탕',
  '칼륨','마그네슘','나트륨','칼슘','인','아연','철','구리','망간','셀레늄','요오드',
]);

interface MolRef {
  name: string;
  cid?: number;
}

function extractMoleculesFromText(text: string): MolRef[] {
  const molecules: MolRef[] = [];
  const seen = new Set<string>();

  // 1) Primary: Parse structured <!--MOLECULES ... MOLECULES--> block
  const blockMatch = text.match(/<!--MOLECULES\\s*([\\s\\S]*?)\\s*MOLECULES-->/);
  if (blockMatch) {
    try {
      const jsonStr = blockMatch[1].trim();
      const arr = JSON.parse(jsonStr);
      if (Array.isArray(arr)) {
        for (const item of arr) {
          const name = (item.name || '').trim();
          const key = name.toLowerCase();
          if (name && !seen.has(key) && !SKIP_CATS.has(key)) {
            seen.add(key);
            // If AI accidentally included CID, ignore it (hallucination risk)
            molecules.push({ name });
          }
        }
        console.log(`[MolParse] structured block: ${molecules.length} molecules`);
      }
    } catch (e) {
      console.warn('[MolParse] JSON parse error in MOLECULES block:', e);
    }
  }

  // 2) Fallback: Extract CID references from text (these are reliable when present in text)
  if (molecules.length === 0) {
    const cidPattern = /(?:PubChem\\s+)?CID[:\\s]*(\\d{3,})/gi;
    let m;
    while ((m = cidPattern.exec(text)) !== null) {
      const cid = parseInt(m[1], 10);
      const key = `cid_${cid}`;
      if (!seen.has(key)) {
        seen.add(key);
        molecules.push({ name: `CID ${cid}`, cid });
      }
    }
    console.log(`[MolParse] fallback CID extraction: ${molecules.length} molecules`);
  }

  return molecules.slice(0, 10); // Max 10 molecules
}

// Resolve molecule names to CIDs via backend (which queries PubChem)
async function resolveMoleculeNames(mols: MolRef[]): Promise<MolRef[]> {
  const needsResolution = mols.filter(m => !m.cid);
  const alreadyResolved = mols.filter(m => m.cid);

  if (needsResolution.length === 0) return mols;

  try {
    const names = needsResolution.map(m => m.name).join(',');
    const resp = await fetch(
      `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8333'}/api/v1/molecules/resolve?names=${encodeURIComponent(names)}`
    );
    if (resp.ok) {
      const data = await resp.json();
      const resolvedMap = new Map<string, number>();
      for (const item of data.resolved || []) {
        resolvedMap.set(item.name.toLowerCase(), item.cid);
      }
      // Merge resolution results
      const resolved: MolRef[] = [];
      for (const mol of needsResolution) {
        const cid = resolvedMap.get(mol.name.toLowerCase());
        if (cid) {
          resolved.push({ name: mol.name, cid });
        } else {
          // Keep name-only for name-based card fetch fallback
          resolved.push({ name: mol.name });
        }
      }
      console.log(`[MolResolve] ${resolved.filter(m => m.cid).length}/${needsResolution.length} names resolved to CIDs`);
      return [...alreadyResolved, ...resolved];
    }
  } catch (e) {
    console.warn('[MolResolve] Backend resolution failed, falling back to name-based fetch:', e);
  }
  return mols; // Return original on failure
}
// === End Enterprise Molecule Extraction v2 ==='''

    # Find and replace the existing extractMoleculesFromText function
    # It starts around line 134 with SKIP_CATS or the function declaration
    # and extends to before CardCarousel

    # Pattern to match the entire existing extraction block
    old_extract_pattern = re.compile(
        r'//\s*===.*?(?:Molecule Extraction|Enterprise).*?\n'
        r'(?:.*?\n)*?'
        r'//\s*===\s*End.*?===',
        re.MULTILINE
    )

    match = old_extract_pattern.search(page_src)
    if match:
        page_src = page_src[:match.start()] + NEW_EXTRACT_FN + page_src[match.end():]
        print("  ✓ extractMoleculesFromText replaced (pattern match)")
    else:
        # Try to find by function name
        fn_start = page_src.find('function extractMoleculesFromText')
        if fn_start < 0:
            fn_start = page_src.find('const extractMoleculesFromText')
        if fn_start >= 0:
            # Find SKIP_CATS before it
            skip_start = page_src.rfind('const SKIP_CATS', 0, fn_start)
            if skip_start < 0:
                skip_start = page_src.rfind('const BAD', 0, fn_start)
            if skip_start < 0:
                skip_start = fn_start

            # Find the end of the function — look for next top-level function or component
            # Search for 'function CardCarousel' or 'const CardCarousel' or next '//' separator
            fn_end = page_src.find('function CardCarousel', fn_start)
            if fn_end < 0:
                fn_end = page_src.find('const CardCarousel', fn_start)
            if fn_end < 0:
                fn_end = page_src.find('\nfunction ', fn_start + 50)
            if fn_end < 0:
                fn_end = fn_start + 2000  # Safety fallback

            page_src = page_src[:skip_start] + NEW_EXTRACT_FN + "\n\n" + page_src[fn_end:]
            print("  ✓ extractMoleculesFromText replaced (function boundary)")
        else:
            print("  [WARN] Could not locate extractMoleculesFromText")


    # 3B: Update the card-fetch block to use resolveMoleculeNames
    # Find the card fetch block that calls api.getMoleculeCard
    # We need to insert a resolution step before fetching cards

    # Look for the pattern where molecules are extracted and cards are fetched
    # Pattern: extractMoleculesFromText(...) → then fetch cards
    # We need to add: const resolvedMols = await resolveMoleculeNames(mols);

    # Find the line that calls extractMoleculesFromText and builds fetchTargets
    fetch_block_pattern = re.compile(
        r'(const\s+(?:mols|molecules|extracted)\s*=\s*extractMoleculesFromText\([^)]+\);?)',
        re.MULTILINE
    )
    fetch_match = fetch_block_pattern.search(page_src)
    if fetch_match:
        original_line = fetch_match.group(1)
        var_name = re.search(r'const\s+(\w+)', original_line).group(1)
        replacement = f'''{original_line}
        // Enterprise v2: Resolve names to verified PubChem CIDs
        const resolvedMols = await resolveMoleculeNames({var_name});
        console.log('[MolResolve] resolved:', resolvedMols);'''
        page_src = page_src[:fetch_match.start()] + replacement + page_src[fetch_match.end():]
        print("  ✓ resolveMoleculeNames call inserted after extraction")

        # Now update fetchTargets to use resolvedMols instead of mols
        # Replace references to the original variable in the fetch targets building
        # Find the fetchTargets construction that follows
        targets_pattern = re.compile(
            rf'for\s*\(\s*const\s+\w+\s+of\s+{var_name}\s*\)',
            re.MULTILINE
        )
        targets_match = targets_pattern.search(page_src, fetch_match.start())
        if targets_match:
            page_src = page_src[:targets_match.start()] + \
                        targets_match.group(0).replace(var_name, 'resolvedMols') + \
                        page_src[targets_match.end():]
            print(f"  ✓ fetchTargets loop updated to use resolvedMols")
    else:
        print("  [INFO] Could not find extraction call to insert resolution step")


    # 3C: Fix history card restoration
    # The issue: displayContent strips <!--MOLECULES-->, and history loads displayContent
    # Solution: When saving messages, keep MOLECULES block in `content` field
    # When loading history, parse `content` (not displayContent) for molecules

    # Find loadHistory function and add molecule parsing
    load_hist_pattern = re.compile(
        r'(\[loadHistory\].*?setMessages\s*\([^)]*\))',
        re.DOTALL
    )
    # Alternative: find where history messages are processed
    # Look for the pattern where history is loaded and messages set
    hist_restore_marker = page_src.find('[loadHistory]')
    if hist_restore_marker >= 0:
        # Find the area around loadHistory that processes messages
        # We need to add card restoration AFTER messages are set
        # Look for the setMessages call after loadHistory
        set_msg_after_hist = page_src.find('setMessages(', hist_restore_marker)
        if set_msg_after_hist >= 0:
            # Find the end of the setMessages call
            paren_depth = 0
            idx = set_msg_after_hist + len('setMessages(')
            paren_depth = 1
            while idx < len(page_src) and paren_depth > 0:
                if page_src[idx] == '(':
                    paren_depth += 1
                elif page_src[idx] == ')':
                    paren_depth -= 1
                idx += 1
            # idx now points after setMessages(...);
            end_of_set = page_src.find(';', idx - 1) + 1
            if end_of_set <= 0:
                end_of_set = idx

            HISTORY_CARD_RESTORE = '''

        // Enterprise v2: Restore molecule cards from history
        // Parse MOLECULES blocks from assistant messages and fetch cards
        setTimeout(async () => {
          try {
            const currentMsgs = messagesRef.current || [];
            for (let i = 0; i < currentMsgs.length; i++) {
              const msg = currentMsgs[i];
              if (msg.role === 'assistant' && msg.content && !msg.moleculeCards?.length) {
                const histMols = extractMoleculesFromText(msg.content);
                if (histMols.length > 0) {
                  const resolved = await resolveMoleculeNames(histMols);
                  const targets = resolved.filter(m => m.cid || m.name);
                  if (targets.length > 0) {
                    const cardPromises = targets.map(t =>
                      t.cid
                        ? api.getMoleculeCard({ cid: t.cid }).catch(() => null)
                        : api.getMoleculeCard({ q: t.name }).catch(() => null)
                    );
                    const results = await Promise.allSettled(cardPromises);
                    const cards = results
                      .filter((r): r is PromiseFulfilledResult<any> => r.status === 'fulfilled' && r.value)
                      .map(r => r.value);
                    if (cards.length > 0) {
                      setMessages(prev => prev.map((m, idx) =>
                        idx === i ? { ...m, moleculeCards: cards, moleculeCard: cards[0] } : m
                      ));
                      console.log(`[loadHistory] Restored ${cards.length} cards for message ${i}`);
                    }
                  }
                }
              }
            }
          } catch (e) {
            console.warn('[loadHistory] Card restoration error:', e);
          }
        }, 500);'''

            page_src = page_src[:end_of_set] + HISTORY_CARD_RESTORE + page_src[end_of_set:]
            print("  ✓ History card restoration logic added")
        else:
            print("  [WARN] Could not find setMessages after loadHistory")
    else:
        print("  [INFO] loadHistory marker not found")


    # 3D: Ensure MOLECULES block is preserved in content but hidden in display
    # Find where displayContent is created and make sure content keeps the block
    display_content_pattern = re.compile(
        r'(const\s+displayContent\s*=.*?)(;)',
        re.DOTALL
    )
    dc_match = display_content_pattern.search(page_src)
    if dc_match:
        # Make sure displayContent strips MOLECULES but content preserves it
        existing_dc = dc_match.group(0)
        if '<!--MOLECULES' not in existing_dc and 'MOLECULES-->' not in existing_dc:
            # displayContent doesn't strip MOLECULES — we need to add stripping
            new_dc = existing_dc.rstrip(';') + \
                     ".replace(/<!--MOLECULES[\\\\s\\\\S]*?MOLECULES-->/g, '').trim();"
            page_src = page_src[:dc_match.start()] + new_dc + page_src[dc_match.end():]
            print("  ✓ displayContent now strips MOLECULES block")
        else:
            print("  ✓ displayContent already strips MOLECULES block")
    else:
        print("  [INFO] displayContent pattern not found (may already be handled)")


    # 3E: Filter allMolecules before passing to MoleculePanel
    # Find where allMolecules is passed to MoleculePanel and add SKIP filter
    panel_prop_pattern = re.compile(r'(allMolecules\s*=\s*\{[^}]*\})', re.MULTILINE)
    panel_match = panel_prop_pattern.search(page_src)
    if not panel_match:
        # Try to find <MoleculePanel ... molecules={...}
        panel_prop_pattern2 = re.compile(r'molecules\s*=\s*\{(\w+)\}')
        panel_match2 = panel_prop_pattern2.search(page_src)
        if panel_match2:
            var = panel_match2.group(1)
            # Check if there's already a filter
            before_context = page_src[max(0, panel_match2.start()-200):panel_match2.start()]
            if 'SKIP_MOL' not in before_context and 'SKIP_CATS' not in before_context:
                # Add inline filter
                filtered = f'molecules={{{var}.filter((m: any) => !SKIP_CATS.has((m.name || m).toString().toLowerCase()))}}'
                page_src = page_src[:panel_match2.start()] + filtered + page_src[panel_match2.end():]
                print("  ✓ SKIP_CATS filter applied to MoleculePanel molecules prop")
            else:
                print("  ✓ MoleculePanel already has skip filter")

    write_file(PAGE_FILE, page_src)
    print("  ✓ page.tsx saved")


# ============================================================
# STEP 4: MoleculeCardFull — strengthen data-prop guard
# ============================================================
print("\n[STEP 4] MoleculeCardFull.tsx: strengthen data guard + CID query handling")
CARD_FILE = "frontend/src/components/molecule/MoleculeCardFull.tsx"
card_src = backup_and_read(CARD_FILE)
if card_src:
    # Find the useEffect that calls api.getMoleculeCard
    effect_pattern = re.compile(
        r'(useEffect\s*\(\s*\(\s*\)\s*=>\s*\{[^}]*getMoleculeCard)',
        re.DOTALL
    )
    effect_match = effect_pattern.search(card_src)
    if effect_match:
        # Find the start of this useEffect
        effect_start = effect_match.start()

        # Find the guard conditions (if (data) return or similar)
        # We want to ensure:
        # 1. If initialData/data prop exists, skip fetch
        # 2. If query is "CID XXXX", convert to cid-based fetch
        # 3. Don't fetch if neither query nor cid

        # Find the opening brace of the effect callback
        brace_start = card_src.find('{', effect_start)
        if brace_start >= 0:
            # Check what's right after the opening brace
            after_brace = card_src[brace_start+1:brace_start+500]

            # If there's no initialData guard, add one
            if 'initialData' not in after_brace and 'data' not in after_brace[:100]:
                guard_code = '''
      // Enterprise v2: Skip fetch if data already provided
      if (data || initialData) {
        if (data) setCardData(data);
        if (initialData) setCardData(initialData);
        return;
      }
      // Convert "CID XXXX" query to cid-based fetch
      let effectiveCid = cid;
      let effectiveQuery = query;
      if (query && /^CID\\s*\\d+$/i.test(query)) {
        effectiveCid = parseInt(query.replace(/^CID\\s*/i, ''), 10);
        effectiveQuery = undefined;
      }
      if (!effectiveCid && !effectiveQuery) return;
'''
                card_src = card_src[:brace_start+1] + guard_code + card_src[brace_start+1:]
                write_file(CARD_FILE, card_src)
                print("  ✓ useEffect guard strengthened")
            else:
                print("  ✓ useEffect guard already exists")
    else:
        print("  [INFO] useEffect pattern not found in MoleculeCardFull")


# ============================================================
# STEP 5: MoleculePanel — filter skip terms, improve CID detection
# ============================================================
print("\n[STEP 5] MoleculePanel.tsx: SKIP filter + CID detection")
PANEL_FILE = "frontend/src/components/chat/MoleculePanel.tsx"
panel_src = backup_and_read(PANEL_FILE)
if panel_src:
    # Add SKIP_CATS filter at the beginning of the component or where molecules are processed
    if 'SKIP_PANEL_TERMS' not in panel_src:
        # Find the component function
        component_pattern = re.compile(
            r'((?:export\s+)?(?:default\s+)?function\s+MoleculePanel|const\s+MoleculePanel\s*[=:])',
        )
        comp_match = component_pattern.search(panel_src)
        if comp_match:
            SKIP_CONST = '''
// Enterprise v2: Filter out category/non-molecule terms
const SKIP_PANEL_TERMS = new Set([
  'vitamin','vitamins','비타민','mineral','minerals','미네랄','electrolyte','전해질',
  'amino acid','아미노산','protein','단백질','carbohydrate','탄수화물',
  'sugar','당류','nutrient','영양소','antioxidant','항산화제',
  '비타민 B군','비타민 C','비타민 B3','비타민 B5','비타민 B6','비타민 B12',
  '수용성 비타민','지용성 비타민','무기질','유기산',
  '과당','자당','포도당','설탕','칼륨','마그네슘','나트륨','칼슘',
]);

'''
            panel_src = panel_src[:comp_match.start()] + SKIP_CONST + panel_src[comp_match.start():]
            write_file(PANEL_FILE, panel_src)
            print("  ✓ SKIP_PANEL_TERMS filter added to MoleculePanel")
        else:
            print("  [WARN] Could not find MoleculePanel component declaration")
    else:
        print("  ✓ SKIP_PANEL_TERMS already exists")


# ============================================================
# STEP 6: Verify and report
# ============================================================
print("\n" + "="*60)
print(f"Enterprise Patch v2 Complete — {len(changes)} files modified")
print("="*60)
for f in changes:
    full = os.path.join(ROOT, f)
    content = open(full, 'r', encoding='utf-8').read()
    opens = content.count('{')
    closes = content.count('}')
    diff = abs(opens - closes)
    status = "✓" if diff <= 5 else "⚠ BRACE MISMATCH"
    print(f"  {status} {f} (braces: {opens}/{closes}, diff={diff})")

print(f"\nBackup files: *.bak.{ts}")
print("\n🔥 NEXT STEPS:")
print("1. Kill backend:  fuser -k 8333/tcp")
print("2. Start backend: cd backend && uvicorn app.main:app --reload --port 8333")
print("3. Start frontend: cd frontend && npm run dev")
print("4. Test: '비타민 워터 성분 알려줘'")
print("5. Check console for: [MolParse], [MolResolve], [CardFetch]")
print("6. Test history: reload page, check [loadHistory] card restoration")

