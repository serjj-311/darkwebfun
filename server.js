const express = require('express');
const fs = require('fs');
const path = require('path');
const cookieParser = require('cookie-parser');
const crypto = require('crypto');

const app = express();
app.use(express.json({ limit: '20mb' }));
app.use(express.urlencoded({ extended: true }));
app.use(cookieParser());

// serve static assets from project root (note: catalog.html is special-cased below)
app.use(express.static(__dirname));

const DATA_FILE = path.join(__dirname, 'products.json');
const USERS_FILE = path.join(__dirname, 'users.json');

function loadUsers() {
  if (fs.existsSync(USERS_FILE)) {
    try {
      return JSON.parse(fs.readFileSync(USERS_FILE, 'utf8'));
    } catch (e) {
      console.error('failed to parse users.json', e);
      return [];
    }
  }
  return [];
}

function saveUsers(u) {
  fs.writeFileSync(USERS_FILE, JSON.stringify(u, null, 2));
}

function hashPassword(pw) {
  return crypto.createHash('sha256').update(pw).digest('hex');
}

function loadProducts() {
  if (fs.existsSync(DATA_FILE)) {
    try {
      return JSON.parse(fs.readFileSync(DATA_FILE, 'utf8'));
    } catch (e) {
      console.error('failed to parse products.json', e);
      return [];
    }
  }
  return [];
}

function saveProducts(prods) {
  fs.writeFileSync(DATA_FILE, JSON.stringify(prods, null, 2));
}

function slugify(text) {
  return text
    .toString()
    .toLowerCase()
    .trim()
    .replace(/\s+/g, '-')
    .replace(/[^a-z0-9\-]/g, '');
}

// make sure server has the special serjj account with infinite balance/slots
(function ensureSerjjServer() {
  const users = loadUsers();
  let u = users.find(u=>u.username==='serjj');
  if (!u) {
    users.push({ username:'serjj', hash:hashPassword('9002'), balance: Infinity, slots: Infinity });
    saveUsers(users);
  }
})();

function generateProductPage(product) {
  return `<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>${product.title}</title>
    <style>
        body{background:#111;color:orange;font-family:Roboto,sans-serif;margin:0;padding:20px;}
        img{max-width:400px;border-radius:10px;}
        a{color:orange;text-decoration:underline;}
        button{font-size:1em;padding:8px 12px;margin-top:10px;background:orange;color:black;border:none;border-radius:6px;cursor:pointer;}
        button:hover{background:#ffc107;}
    </style>
</head>
<body>
    <h1>${product.title}</h1>
    <img src="${product.img}" alt="${product.title}" />
    <p>Price: <strong>${product.price}</strong></p>
    <p>${product.description}</p>
    <p>
        <a href="catalog.html">← Back to catalog</a>
    </p>
    <p>
        <a href="add.html?slug=${product.slug}">✎ Edit</a>
    </p>
</body>
</html>`;
}

app.post('/add', (req, res) => {
  const { title, description, price, img, uploader } = req.body;
  if (!title || !price || !img) {
    return res.status(400).json({ success: false, message: 'missing fields' });
  }

  const products = loadProducts();
  const slug = slugify(title);
  const filename = slug + '.html';

  const product = { title, description, price, img, slug, filename };
  if (uploader) product.uploader = uploader;

  // generate product page
  const pageHtml = generateProductPage(product);

  try {
    fs.writeFileSync(path.join(__dirname, filename), pageHtml);
  } catch (err) {
    console.error('failed to write product page', err);
    return res.status(500).json({ success: false, message: 'write error' });
  }

  products.push(product);
  saveProducts(products);
  res.json({ success: true, filename });
});

app.post('/edit', (req, res) => {
  const { slug, title, description, price, img, uploader } = req.body;
  if (!slug || !title || !price || !img) {
    return res.status(400).json({ success: false, message: 'missing fields' });
  }

  const products = loadProducts();
  const idx = products.findIndex(p => p.slug === slug);
  if (idx === -1) {
    return res.status(404).json({ success: false, message: 'product not found' });
  }

  const newSlug = slugify(title);
  const newFilename = newSlug + '.html';

  // update object
  const updated = { title, description, price, img, slug: newSlug, filename: newFilename };
  // preserve or override uploader
  if (uploader) {
    updated.uploader = uploader;
  } else if (products[idx].uploader) {
    updated.uploader = products[idx].uploader;
  }

  // if slug changed, delete/rename old page later
  const oldFilename = products[idx].filename;

  products[idx] = updated;
  saveProducts(products);

  // rewrite page
  try {
    fs.writeFileSync(path.join(__dirname, newFilename), generateProductPage(updated));
    if (oldFilename !== newFilename && fs.existsSync(path.join(__dirname, oldFilename))) {
      fs.unlinkSync(path.join(__dirname, oldFilename));
    }
  } catch (err) {
    console.error('failed to write edited page', err);
    return res.status(500).json({ success: false, message: 'write error' });
  }

  res.json({ success: true, filename: newFilename });
});

// allow removal of a product (e.g. after purchase or manual delete)
app.post('/delete', (req, res) => {
  const { slug } = req.body;
  if (!slug) {
    return res.status(400).json({ success: false, message: 'missing slug' });
  }
  let products = loadProducts();
  const idx = products.findIndex(p => p.slug === slug);
  if (idx !== -1) {
    const filename = products[idx].filename;
    products.splice(idx, 1);
    saveProducts(products);
    if (filename && fs.existsSync(path.join(__dirname, filename))) {
      fs.unlinkSync(path.join(__dirname, filename));
    }
  }
  res.json({ success: true });
});

// endpoint for listing all products
app.get('/products.json', (req, res) => {
  const all = loadProducts();
  res.json(all);
});

// endpoint for listing all users (serjj will use this)
app.get('/users.json', (req, res) => {
  const all = loadUsers();
  res.json(all);
});

// edit user fields such as balance, slots, password
app.post('/user/edit', (req, res) => {
  const { username, updates } = req.body;
  if (!username || !updates) {
    return res.status(400).json({ success: false, message: 'missing parameters' });
  }
  const users = loadUsers();
  const idx = users.findIndex(u => u.username === username);
  if (idx === -1) {
    return res.status(404).json({ success: false, message: 'user not found' });
  }
  const user = users[idx];
  // apply allowed updates
  if (updates.balance !== undefined) user.balance = updates.balance;
  if (updates.slots !== undefined) user.slots = updates.slots;
  if (updates.password !== undefined) user.hash = hashPassword(updates.password);
  if (updates.username && updates.username !== username) {
    // rename user, also update cookie maybe
    if (users.find(u=>u.username===updates.username)) {
      return res.status(409).json({ success: false, message: 'username exists' });
    }
    user.username = updates.username;
  }
  users[idx] = user;
  saveUsers(users);
  res.json({ success: true });
});

// delete an account
app.post('/user/delete', (req, res) => {
  const { username } = req.body;
  if (!username) {
    return res.status(400).json({ success: false, message: 'missing username' });
  }
  let users = loadUsers();
  const idx = users.findIndex(u => u.username === username);
  if (idx !== -1) {
    users.splice(idx, 1);
    saveUsers(users);
  }
  res.json({ success: true });
});

// registration and login
app.post('/register', (req, res) => {
  const { username, password } = req.body;
  if (!username || !password) {
    return res.status(400).json({ success: false, message: 'missing fields' });
  }
  const users = loadUsers();
  if (users.find(u => u.username === username)) {
    return res.status(409).json({ success: false, message: 'username taken' });
  }
  users.push({ username, hash: hashPassword(password), balance: 2500, slots: 6 });
  saveUsers(users);
  // automatically log user in by setting cookie
  res.cookie('user', username, { maxAge: 1000 * 60 * 60 * 24 });
  res.json({ success: true, user: { username, balance: 2500, slots: 6 } });
});

app.post('/login', (req, res) => {
  const { username, password } = req.body;
  const users = loadUsers();
  const u = users.find(u => u.username === username);
  if (!u || u.hash !== hashPassword(password)) {
    return res.status(401).json({ success: false, message: 'invalid credentials' });
  }
  // set simple cookie
  res.cookie('user', username, { maxAge: 1000 * 60 * 60 * 24 });
  // return some profile info
  res.json({ success: true, user: { username: u.username, balance: u.balance||0, slots: u.slots||6 } });
});

// protect catalog page: redirect to login if no cookie
app.get('/catalog.html', (req, res) => {
  if (req.cookies && req.cookies.user) {
    return res.sendFile(path.join(__dirname, 'catalog.html'));
  }
  res.redirect('/login.html');
});

const PORT = process.env.PORT || 3000;
app.listen(PORT, () => console.log(`server started on http://localhost:${PORT}`));