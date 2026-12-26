import urllib.request, json

req = urllib.request.Request(
    'https://airy-midnightblue-spoonbill-57.hostingersite.com/wp-json/wp/v2/pages?per_page=100',
    headers={'User-Agent': 'Mozilla/5.0'}
)
resp = urllib.request.urlopen(req)
pages = json.loads(resp.read().decode('utf-8'))
print(f"Total Pages: {len(pages)}")
missing_meta = 0
missing_kw = 0
for p in pages:
    pid = p.get('id')
    title = p.get('title', {}).get('rendered', '')
    yoast = p.get('yoast_head_json', {}) or {}
    meta_desc = yoast.get('description', '') or p.get('meta', {}).get('_yoast_wpseo_metadesc', '')
    focus_kw = p.get('meta', {}).get('_yoast_wpseo_focuskw', '')
    if not meta_desc:
        missing_meta += 1
    if not focus_kw:
        missing_kw += 1
    print(f"Page #{pid}: {title[:35]} | Meta: {bool(meta_desc)} | KW: {bool(focus_kw)}")

print(f"\nSummary Pages: Total={len(pages)}, Missing Meta={missing_meta}, Missing KW={missing_kw}")

# Now check posts for duplicate titles
req_posts = urllib.request.Request(
    'https://airy-midnightblue-spoonbill-57.hostingersite.com/wp-json/wp/v2/posts?per_page=100',
    headers={'User-Agent': 'Mozilla/5.0'}
)
resp_posts = urllib.request.urlopen(req_posts)
posts = json.loads(resp_posts.read().decode('utf-8'))
print(f"\nTotal Posts: {len(posts)}")
post_titles = {}
for post in posts:
    ptid = post.get('id')
    title = post.get('title', {}).get('rendered', '').strip()
    post_titles.setdefault(title, []).append(ptid)

duplicates = {k: v for k, v in post_titles.items() if len(v) > 1}
print(f"Duplicate Titles Count: {len(duplicates)}")
for k, v in duplicates.items():
    print(f"Duplicate: '{k}' on Post IDs: {v}")
