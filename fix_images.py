import json
with open('backend/src/data/products.json', 'r') as f:
    products = json.load(f)

fixed = 0
for p in products:
    if p.get('store') == 'Daraz' and '.avif' in p.get('image_url', ''):
        p['image_url'] = p['image_url'].replace('_200x200q80.avif', '_200x200q80.jpg')
        fixed += 1

with open('backend/src/data/products.json', 'w') as f:
    json.dump(products, f, indent=2, ensure_ascii=False)

print(f'Fixed {fixed} Daraz image URLs')
