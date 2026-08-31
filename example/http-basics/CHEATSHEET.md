# HTTP & Web Basics — demo course

# OVERVIEW
**Thesis:** HTTP is a stateless, text-based request/response protocol. Almost every confusing thing about the
web — why a login needs a cookie, why a stale page won't go away, why a form resubmits on refresh — falls out
of that one sentence. Learn to read a raw exchange and most of it stops being mysterious.

**Everything hangs off these ideas:**
- One request, one response. The server remembers nothing between them unless you hand it something that says who you are.
- The request line names a **method** and a **target**; the method is a *promise* about what the request does.
- The response opens with a **status code** whose first digit tells you who to blame.
- Everything else — caching, cookies, sessions, redirects — is a header convention layered on top.

*This is a two-chapter demo course, written to show the pipeline end to end. It is not a complete HTTP reference.*

---

## Chapter 1 — The Request/Response Cycle

**TL;DR:** An HTTP exchange is two blobs of text. The client sends a **request line** (method, target,
version), then **headers**, then an optional **body**; the server answers with a **status line**, its own
headers, and its own body. The protocol is **stateless** — the server holds no memory of the previous
request — and that single constraint is what forces cookies, tokens and sessions to exist. Methods carry
promises the protocol cannot enforce: **safe** means read-only, **idempotent** means repeating it changes
nothing further.

### 1. The shape of an exchange

**Request line** — the first line of a request: method, target, protocol version.
- **Why:** it is the whole intent of the request in one line; everything after it is metadata or payload.
- **How:** `GET /search?q=http HTTP/1.1` — method `GET`, target `/search?q=http`, version `HTTP/1.1`.
- **vs.** the **status line** opens a response instead: `HTTP/1.1 404 Not Found`.

**Headers** — `Name: value` pairs, one per line, ending with a blank line.
- **Why:** they carry everything the protocol needs to know that isn't the body: content type, length, host, credentials, cache rules.
- **How:** case-insensitive names, terminated by an empty line, which is what tells the parser the body starts next.
- **e.g.** `Host: example.com`, `Content-Type: application/json`, `Content-Length: 42`.
- **Gotcha:** `Host` is the one request header HTTP/1.1 makes mandatory — one IP can serve many sites, so the server needs to be told which one you meant.

**Body** — the optional payload after the blank line.
- **Why:** `GET` rarely has one; `POST` and `PUT` almost always do.
- **How:** its length is given by `Content-Length`, or framed in pieces by `Transfer-Encoding: chunked`.

### 2. Statelessness, and what it forces

**Statelessness** — the server treats every request as if it had never seen you before.
- **Why:** it makes servers cheap to scale, because any server can answer any request. It also means a logged-in user is a fiction the client has to re-establish on every single request.
- **How:** the client re-sends its identity each time, usually a `Cookie` header or an `Authorization: Bearer …` token.
- **vs.** a **session** is state the *server* keeps, found by an opaque id in a cookie. A **token** carries the claims itself, so the server stores nothing.

**Cookie** — a small named value the server asks the browser to store and send back.
- **How:** response says `Set-Cookie: sid=abc123; HttpOnly; Secure; SameSite=Lax`; every later matching request carries `Cookie: sid=abc123`.
- **Why:** it is the standard answer to statelessness — the browser becomes the thing that remembers.
- **Gotcha:** `HttpOnly` hides it from JavaScript, `Secure` restricts it to HTTPS, `SameSite` limits cross-site sending. Leaving those off is how session cookies get stolen.

### 3. Methods and the promises they make

**Safe method** — one that is only meant to read.
- **e.g.** `GET`, `HEAD`, `OPTIONS`.
- **Gotcha:** the protocol cannot enforce it. A `GET /delete?id=7` that really deletes is legal HTTP and a genuinely bad idea — crawlers, prefetchers and link previews follow `GET` links unasked.

**Idempotent method** — repeating it has the same effect as doing it once.
- **e.g.** `GET`, `PUT`, `DELETE`, `HEAD`. Deleting the same row twice leaves it deleted.
- **vs.** `POST` is neither safe nor idempotent, which is exactly why a browser warns you before resubmitting a form.

**PUT vs POST** — `PUT` replaces the resource at a target the client chose; `POST` submits data to a resource that decides what to do with it.
- **e.g.** `PUT /users/7` overwrites user 7. `POST /users` creates a user and tells you its new URL in `Location`.

### 🔑 Key terms
request line — method, target and version, the first line of a request · status line — version, status code and reason phrase, the first line of a response · header — a `Name: value` metadata pair · body — the optional payload after the blank line · Host — the mandatory HTTP/1.1 header naming the site you want · Content-Length — the body's size in bytes · statelessness — the server keeps no memory between requests · session — server-side state found by an id in a cookie · token — self-describing credential that needs no server storage · cookie — a value the server asks the browser to store and resend · HttpOnly — cookie flag hiding it from JavaScript · SameSite — cookie flag limiting cross-site sending · safe method — read-only by intent · idempotent method — repeating it changes nothing further · PUT — replace the resource at a client-chosen target · POST — submit data and let the resource decide

### 🎯 Quiz Hooks
- Q: What three things does a request line contain? → A: The method, the request target, and the protocol version — e.g. `GET /search?q=http HTTP/1.1`.
- Q: What tells an HTTP parser that the headers have ended and the body has begun? → A: A blank line. Headers are terminated by an empty line, and anything after it is body.
- Q: Which request header does HTTP/1.1 make mandatory, and why? → A: `Host`. One IP address can serve many sites, so the server must be told which one the request is for.
- Q: What does "stateless" actually cost you? → A: The server remembers nothing between requests, so the client must re-prove who it is on every request — that is why cookies and tokens exist.
- Q: What is the difference between a session and a token? → A: A session keeps the state on the server and the cookie holds only an opaque id; a token carries the claims itself, so the server stores nothing.
- Q: What does `HttpOnly` do to a cookie? → A: It prevents JavaScript from reading it, so an XSS bug can't simply exfiltrate the session.
- Q: What does it mean for a method to be *safe*? → A: It is intended to read only and not change server state. The protocol cannot enforce it — a `GET` that deletes is legal and dangerous.
- Q: Why is a `GET` that deletes something especially bad? → A: Crawlers, prefetchers and link previews follow `GET` links without being asked, so the deletion happens unattended.
- Q: What does *idempotent* mean, and which common method isn't? → A: Repeating the request has the same effect as doing it once. `POST` is not idempotent, which is why browsers warn before resubmitting a form.
- Q: When would you use `PUT` rather than `POST`? → A: When the client picks the target and is replacing the whole resource there. `POST` submits to a resource that decides what to do, typically creating a new one.
- Q: How is a body's length communicated? → A: Either `Content-Length` in bytes, or `Transfer-Encoding: chunked`, which frames the body in self-describing pieces.

---

## Chapter 2 — Status Codes, Redirects and Caching

**TL;DR:** A response's first digit assigns blame: **2xx** worked, **3xx** go elsewhere, **4xx** the client
was wrong, **5xx** the server broke. Redirects differ in whether they are permanent and whether the method
survives. Caching is the other half of the chapter: `Cache-Control` sets the rules, `ETag` and
`Last-Modified` let a client ask "still fresh?" and get a bodyless **304** if so. Most "why won't this page
update" bugs are a caching header, not a code bug.

### 1. Reading a status code

**First-digit rule** — the class tells you where the problem is before you know the code.
- **How:** 1xx informational · 2xx success · 3xx redirection · 4xx client error · 5xx server error.
- **Why:** it lets a client handle a code it has never seen. An unknown `499` is still known to be the client's fault.

**The codes worth memorising:**
- **200 OK** — success, body included. **201 Created** — a new resource exists, its URL is in `Location`. **204 No Content** — success with deliberately no body.
- **301 Moved Permanently** / **308 Permanent Redirect** — the resource has a new home; update your links.
- **302 Found** / **307 Temporary Redirect** — go there this time only.
- **304 Not Modified** — your cached copy is still good; no body follows.
- **400 Bad Request** — malformed. **401 Unauthorized** — you have not authenticated. **403 Forbidden** — you have, and you still may not. **404 Not Found**. **429 Too Many Requests** — slow down.
- **500 Internal Server Error** — the server threw. **503 Service Unavailable** — temporarily down or overloaded.
- **Gotcha:** **401 vs 403** is the classic mix-up. 401 means *who are you?* and comes with a `WWW-Authenticate` challenge; 403 means *I know who you are and the answer is no*.

### 2. Redirects: permanence and method preservation

**301/302 vs 307/308** — the older pair is widely mishandled; the newer pair is explicit.
- **How:** in practice, browsers turn a `POST` into a `GET` when following 301 and 302. **307 and 308 preserve the original method and body.**
- **Why:** if a payment `POST` is silently downgraded to a `GET`, the request arrives without its body. Use 307/308 when the method must survive.
- **vs.** permanence is the other axis: 301 and 308 are permanent (cacheable, links should be updated), 302 and 307 are temporary.

### 3. Caching and conditional requests

**Cache-Control** — the header that sets the caching rules.
- **How:** `max-age=3600` (fresh for an hour) · `no-cache` (may store, must revalidate before use) · `no-store` (never write it down) · `private` (browser only, not shared proxies).
- **Gotcha:** `no-cache` does *not* mean "don't cache". `no-store` means that. Conflating the two is the single most common caching mistake.

**ETag** — an opaque version tag for a response body.
- **How:** server sends `ETag: "v9"`; the client's next request carries `If-None-Match: "v9"`; if it still matches, the server answers **304 Not Modified** with no body.
- **Why:** it turns a repeat fetch into a few hundred bytes instead of a full download.
- **vs.** `Last-Modified` + `If-Modified-Since` does the same job with a timestamp, which is weaker — it has one-second resolution and can't tell a rewrite that produced identical bytes from a real change.

**Conditional request** — a request that asks the server to answer only if something changed.
- **e.g.** `If-None-Match` for cache revalidation; `If-Match` on a `PUT` to prevent a lost update when two clients edit at once.

### 🔑 Key terms
first-digit rule — 1xx info, 2xx success, 3xx redirect, 4xx client error, 5xx server error · 200 OK — success with a body · 201 Created — new resource, URL in `Location` · 204 No Content — success, no body by design · 301 — permanent redirect, method not preserved in practice · 302 — temporary redirect, method not preserved in practice · 304 Not Modified — cached copy still valid, no body · 307 — temporary redirect preserving method and body · 308 — permanent redirect preserving method and body · 400 Bad Request — malformed request · 401 Unauthorized — not authenticated, comes with `WWW-Authenticate` · 403 Forbidden — authenticated but not permitted · 429 Too Many Requests — rate limited · 500 Internal Server Error — the server threw · 503 Service Unavailable — temporarily down · Cache-Control — the header carrying caching rules · max-age — seconds a response stays fresh · no-cache — store but revalidate before use · no-store — never persist the response · ETag — opaque version tag for a body · If-None-Match — conditional request header carrying an ETag · Last-Modified — timestamp-based validator · conditional request — one answered only if the precondition holds

### 🎯 Quiz Hooks
- Q: What does the first digit of a status code tell you? → A: The class: 1xx informational, 2xx success, 3xx redirection, 4xx client error, 5xx server error — so an unknown code can still be handled.
- Q: What is the difference between 401 and 403? → A: 401 means you have not authenticated and comes with a `WWW-Authenticate` challenge; 403 means you are authenticated and still not permitted.
- Q: When should a server return 204 rather than 200? → A: When the request succeeded and there is deliberately no body to send — a successful `DELETE`, for example.
- Q: What must accompany a 201 Created? → A: A `Location` header giving the URL of the newly created resource.
- Q: Why does 307 exist when 302 already did? → A: Because browsers in practice turn a `POST` into a `GET` when following 302; 307 preserves the original method and body.
- Q: Which redirects are permanent? → A: 301 and 308. 302 and 307 are temporary.
- Q: What does a 304 response contain? → A: Headers only, no body — it tells the client its cached copy is still valid.
- Q: What is the difference between `no-cache` and `no-store`? → A: `no-cache` allows storing but requires revalidation before each use; `no-store` forbids keeping the response at all.
- Q: What does `Cache-Control: private` mean? → A: Only the end user's own browser may cache it; shared caches and proxies may not.
- Q: How does an ETag save bandwidth? → A: The client re-sends the tag as `If-None-Match`; if the body has not changed, the server replies 304 with no body instead of resending it.
- Q: Why is `ETag` a better validator than `Last-Modified`? → A: `Last-Modified` has one-second resolution and tracks time rather than content, so it can miss a fast change and can report a change when the bytes are identical.
- Q: What problem does `If-Match` on a `PUT` solve? → A: The lost update — the write is rejected if someone else changed the resource since you read it.
- Q: You changed a page and users still see the old one. Where do you look first? → A: The caching headers — `Cache-Control` freshness and the validators — before suspecting the application code.
