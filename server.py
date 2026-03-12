#!/usr/bin/env python3
"""
Lightweight HTTP server that replicates the Node.js behaviour using only the
Python standard library. Run with `python3 server.py`.
"""
import http.server
import json
import os
import urllib.parse
import hashlib
from http import HTTPStatus

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(ROOT, 'products.json')
USERS_FILE = os.path.join(ROOT, 'users.json')

PORT = 3000

# helpers

def load_json(path):
    if os.path.exists(path):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return []
    return []


def save_json(path, obj):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(obj, f, indent=2)


def hash_password(pw):
    return hashlib.sha256(pw.encode('utf-8')).hexdigest()


def slugify(text):
    s = text.lower().strip()
    s = ''.join(c if c.isalnum() or c=='-' else '-' for c in s)
    s = '-'.join(filter(None, s.split('-')))
    return s


def ensure_serjj():
    users = load_json(USERS_FILE)
    for u in users:
        if u.get('username') == 'serjj':
            return
    users.append({'username':'serjj','hash':hash_password('9002'),'balance':float('inf'),'slots':float('inf')})
    save_json(USERS_FILE, users)

ensure_serjj()

class Handler(http.server.SimpleHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get('Content-Length',0))
        body = self.rfile.read(length)
        try:
            data = json.loads(body.decode('utf-8'))
        except Exception:
            data = {}
        if self.path == '/add':
            title = data.get('title')
            description = data.get('description')
            price = data.get('price')
            img = data.get('img')
            uploader = data.get('uploader')
            if not title or not price or not img:
                self.respond(HTTPStatus.BAD_REQUEST, {'success':False,'message':'missing fields'})
                return
            products = load_json(DATA_FILE)
            slug = slugify(title)
            filename = slug + '.html'
            prod = {'title':title,'description':description,'price':price,'img':img,'slug':slug,'filename':filename}
            if uploader: prod['uploader'] = uploader
            products.append(prod)
            save_json(DATA_FILE, products)
            # generate simple product page
            page = generate_product_page(prod)
            open(os.path.join(ROOT, filename),'w',encoding='utf-8').write(page)
            self.respond(HTTPStatus.OK, {'success':True,'filename':filename})
        elif self.path == '/edit':
            slug = data.get('slug')
            title = data.get('title')
            description = data.get('description')
            price = data.get('price')
            img = data.get('img')
            uploader = data.get('uploader')
            if not slug or not title or not price or not img:
                self.respond(HTTPStatus.BAD_REQUEST, {'success':False,'message':'missing fields'})
                return
            products = load_json(DATA_FILE)
            idx = next((i for i,p in enumerate(products) if p.get('slug')==slug), -1)
            if idx == -1:
                self.respond(HTTPStatus.NOT_FOUND, {'success':False,'message':'product not found'})
                return
            new_slug = slugify(title)
            new_filename = new_slug + '.html'
            updated = {'title':title,'description':description,'price':price,'img':img,'slug':new_slug,'filename':new_filename}
            if uploader: updated['uploader']=uploader
            else:
                if 'uploader' in products[idx]: updated['uploader']=products[idx]['uploader']
            oldfile = products[idx].get('filename')
            products[idx] = updated
            save_json(DATA_FILE, products)
            open(os.path.join(ROOT,new_filename),'w',encoding='utf-8').write(generate_product_page(updated))
            if oldfile and oldfile!=new_filename and os.path.exists(os.path.join(ROOT,oldfile)):
                os.remove(os.path.join(ROOT,oldfile))
            self.respond(HTTPStatus.OK, {'success':True,'filename':new_filename})
        elif self.path == '/delete':
            slug = data.get('slug')
            if not slug:
                self.respond(HTTPStatus.BAD_REQUEST, {'success':False,'message':'missing slug'})
                return
            prods = load_json(DATA_FILE)
            idx = next((i for i,p in enumerate(prods) if p.get('slug')==slug), -1)
            if idx != -1:
                filename = prods[idx].get('filename')
                prods.pop(idx)
                save_json(DATA_FILE, prods)
                if filename and os.path.exists(os.path.join(ROOT,filename)):
                    os.remove(os.path.join(ROOT,filename))
            self.respond(HTTPStatus.OK, {'success':True})
        elif self.path == '/register':
            username = data.get('username')
            password = data.get('password')
            if not username or not password:
                self.respond(HTTPStatus.BAD_REQUEST, {'success':False,'message':'missing fields'})
                return
            users = load_json(USERS_FILE)
            if any(u.get('username')==username for u in users):
                self.respond(HTTPStatus.CONFLICT, {'success':False,'message':'username taken'})
                return
            users.append({'username':username,'hash':hash_password(password),'balance':2500,'slots':6})
            save_json(USERS_FILE, users)
            self.send_response(HTTPStatus.OK)
            self.send_header('Set-Cookie', f'user={username}; Max-Age=86400')
            self.send_header('Content-Type','application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'success':True,'user':{'username':username,'balance':2500,'slots':6}}).encode('utf-8'))
        elif self.path == '/login':
            username = data.get('username')
            password = data.get('password')
            users = load_json(USERS_FILE)
            u = next((u for u in users if u.get('username')==username), None)
            if not u or u.get('hash')!=hash_password(password):
                self.respond(HTTPStatus.UNAUTHORIZED, {'success':False,'message':'invalid credentials'})
                return
            self.send_response(HTTPStatus.OK)
            self.send_header('Set-Cookie', f'user={username}; Max-Age=86400')
            self.send_header('Content-Type','application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'success':True,'user':{'username':username,'balance':u.get('balance',0),'slots':u.get('slots',6)}}).encode('utf-8'))
        elif self.path == '/user/edit':
            username = data.get('username')
            updates = data.get('updates')
            if not username or not updates:
                self.respond(HTTPStatus.BAD_REQUEST, {'success':False,'message':'missing parameters'})
                return
            users = load_json(USERS_FILE)
            idx = next((i for i,u in enumerate(users) if u.get('username')==username), -1)
            if idx == -1:
                self.respond(HTTPStatus.NOT_FOUND, {'success':False,'message':'user not found'})
                return
            u = users[idx]
            if 'balance' in updates: u['balance']=updates['balance']
            if 'slots' in updates: u['slots']=updates['slots']
            if 'password' in updates: u['hash']=hash_password(updates['password'])
            if 'username' in updates and updates['username']!=username:
                if any(x.get('username')==updates['username'] for x in users):
                    self.respond(HTTPStatus.CONFLICT, {'success':False,'message':'username exists'})
                    return
                u['username']=updates['username']
            users[idx]=u
            save_json(USERS_FILE, users)
            self.respond(HTTPStatus.OK, {'success':True})
        elif self.path == '/user/delete':
            username = data.get('username')
            if not username:
                self.respond(HTTPStatus.BAD_REQUEST, {'success':False,'message':'missing username'})
                return
            users = load_json(USERS_FILE)
            users = [u for u in users if u.get('username')!=username]
            save_json(USERS_FILE, users)
            self.respond(HTTPStatus.OK, {'success':True})
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def do_GET(self):
        if self.path == '/products.json':
            prods = load_json(DATA_FILE)
            self.respond(HTTPStatus.OK, prods)
        elif self.path == '/users.json':
            users = load_json(USERS_FILE)
            self.respond(HTTPStatus.OK, users)
        else:
            return http.server.SimpleHTTPRequestHandler.do_GET(self)

    def respond(self, code, obj):
        self.send_response(code)
        self.send_header('Content-Type','application/json')
        self.end_headers()
        self.wfile.write(json.dumps(obj).encode('utf-8'))


def generate_product_page(product):
    return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"/><title>{product['title']}</title></head>
<body>
<h1>{product['title']}</h1>
<img src="{product['img']}" alt="{product['title']}" style="max-width:400px;"/>
<p>Price: <strong>{product['price']}</strong></p>
<p>{product.get('description','')}</p>
<p><a href="catalog.html">← Back to catalog</a></p>
<p><a href="add.html?slug={product['slug']}">✎ Edit</a></p>
</body>
</html>"""

if __name__ == '__main__':
    os.chdir(ROOT)
    from socketserver import ThreadingTCPServer
    print(f"Starting Python server on port {PORT}...")
    httpd = ThreadingTCPServer(('0.0.0.0', PORT), Handler)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("Shutting down.")
        httpd.server_close()
