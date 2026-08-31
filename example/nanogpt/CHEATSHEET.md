# Let's reproduce GPT-2 (124M) — Andrej Karpathy

# OVERVIEW
**Thesis:** A GPT is a small pile of matrix multiplies wrapped in a training loop, and reproducing GPT-2
124M is now an afternoon and about ten dollars of rented GPU. Almost none of the difficulty is in the model
code — under a hundred lines gets you the architecture. The difficulty is everywhere else: making the
hardware actually busy, copying optimization settings the original paper never wrote down, simulating a
half-million-token batch on a GPU that fits sixteen thousand, and finding an evaluation that tells you
whether any of it worked.

**Everything hangs off these ideas:**
- **The architecture is the easy part.** Token embeddings + learned positions + N identical blocks (attention = communicate, MLP = think) + a final layer norm + one big classifier. GPT-2's only real departures from the 2017 Transformer are pre-norm blocks and one extra final layer norm.
- **Precision and memory traffic set the speed, not FLOPs.** Most training steps are memory-bandwidth-bound: the tensor cores sit idle waiting for data. Every big win in this video comes from moving fewer bytes, not doing less arithmetic — FlashAttention does *more* FLOPs and is faster.
- **Batch size is an optimization hyperparameter, not a hardware property.** Gradient accumulation decouples the two, so the batch size the paper used is reachable on whatever GPU you have. It comes with one subtle normalization bug that silently changes your gradients.
- **The papers are half-documented.** GPT-2 released weights but almost no training details; GPT-3 released details but no weights. Reproducing GPT-2 means reading GPT-3's hyperparameter tables.
- **You cannot see progress without an eval.** Validation loss on your own data distribution is not comparable to anything. A held-out, standard, *smooth* benchmark (here HellaSwag) is what lets you say you matched a published checkpoint.

*This is a four-part course built from a single four-hour video transcript, one part per section of the
video. It follows one narrative — an empty file to a model that beats the released GPT-2 124M checkpoint —
so the parts are meant to be studied in order.*

---

## Part 1 — Building the model and the first training loop

**TL;DR:** Start at the target: load OpenAI's released GPT-2 124M weights through HuggingFace's PyTorch
port, then write your own `GPT` module whose parameter names match, so the state dict drops straight in.
The model is **12 layers, 12 heads, 768 channels, 1024 context, 50257 vocab**. Each block is
**pre-norm**: `x = x + attn(ln_1(x))`, `x = x + mlp(ln_2(x))` — normalization *outside* the residual
stream, which keeps a clean gradient path from the loss to the tokens. Then swap the pretrained weights
for random init, add a data loader and a loss, and check three things before trusting any of it: the
initial loss matches `-ln(1/vocab)`, the model can **overfit a single batch**, and the **token embedding
and the classifier are the same tensor** (weight tying, ~30 % of the parameters).

### 1. What is actually being reproduced

**GPT-2 124M** — the smallest of the four models OpenAI released in 2019 (124M → 1558M parameters).
- **How:** 12 transformer layers, 12 attention heads, 768 embedding channels, block size (max context) 1024, vocabulary 50257.
- **Why the small one:** releases come as a miniseries so you can plot model size against downstream metrics and read off scaling laws. Reproducing the smallest is cheap enough to do end to end — roughly an hour and about $10 of rented cloud GPU.
- **Gotcha:** the parameter-count table in the GPT-2 paper is wrong; the repository acknowledges an error in how the parameters were summed.
- **vs.** GPT-2 released **weights but almost no training detail**; GPT-3 released **detail but no weights**. The architectures are close enough (GPT-3 mainly widens context 1024 → 2048) that you reproduce GPT-2 using GPT-3's documented hyperparameters.

**Vocabulary 50257** — 50,000 BPE merges + 256 raw byte tokens + 1 special `<|endoftext|>` token (id 50256).
- **How:** `<|endoftext|>` delimits documents and doubles as the token you start generation from.

**Why not the original code:** OpenAI's released GPT-2 code is TensorFlow and inference-only.
- **How:** HuggingFace's `GPT2LMHeadModel.from_pretrained("gpt2")` already ported the weights to PyTorch — `"gpt2"` is the **124M** model, `"gpt2-xl"` is the 1.5B one.
- **Why:** loading someone's checkpoint into *your* class proves you are in the same model family; after that you only have to rediscover a good setting of the weights.

### 2. The skeleton, and GPT-2's two departures from the Transformer

**Decoder-only** — GPT-2 deletes the encoder stack and the cross-attention that read from it.
- **How:** what remains is embeddings → N identical blocks → final norm → classifier.

**The two GPT-2 changes** (paper §2.3) — layer norms move, and one is added.
- **How:** normalization moves to *before* each sub-layer (**pre-norm**), and an extra layer norm is inserted before the final classifier.
- **Why:** in the original post-norm design the residual pathway runs *through* a normalization. Pre-norm leaves a single clean residual stream from the supervision all the way down to the tokens.
- **Intuition:** addition distributes gradient equally to both of its branches, so a clean residual stream hands the gradient from the top straight to the inputs, unchanged, while each block still adds its own contribution on the side.

**Module layout** (names chosen to match HuggingFace, so the state dict ports cleanly):
- `transformer.wte` — token embedding, 50257 × 768. `transformer.wpe` — position embedding, 1024 × 768.
- `transformer.h` — a `ModuleList` of 12 blocks, indexed `h.0 … h.11`. `transformer.ln_f` — the added final norm.
- `lm_head` — `Linear(768, 50257, bias=False)`, the classifier.
- **Gotcha:** `nn.Embedding` is just a wrapper around one tensor that you index by row — nothing more.

**Learned positional embeddings** — GPT-2 trains `wpe` from random init like any other parameter.
- **vs.** the original Transformer *fixed* its positional encodings to sinusoids of different frequencies.
- **e.g.** trained `wpe` rows come out looking sinusoid-like anyway — the optimization rediscovers the structure. In the released 124M checkpoint the curves are still visibly jagged, a fingerprint of an under-trained model.

### 3. Inside a block: attention is reduce, MLP is map

**Attention** — the only place tokens exchange information.
- **How:** each token emits a query, key and value; queries dot keys to score how interesting tokens find each other; a causal mask blocks attention to the future; softmax normalizes to 1; the weights times the values is a weighted sum of what the token found interesting.
- **Intuition:** it is a **reduce** — a pooling, aggregating, weighted-sum operation across the sequence.
- **How (efficient form):** one `c_attn` linear produces q, k and v at once (768 → 3×768), then splits; the head count is folded into the batch dimension so PyTorch runs all heads in parallel; a final transpose-and-view *is* the concatenation of heads. Mathematically identical to looping over separate head modules — just faster.

**MLP** — the per-token computation, with no cross-token communication at all.
- **How:** `Linear(768 → 3072)` → GELU → `Linear(3072 → 768)`, i.e. a 4× inner width.
- **Intuition:** it is a **map**. So a Transformer is a repeated application of map-reduce: tokens communicate, then each thinks about what it gathered, and every block iteratively refines the residual stream.

**GELU** — the nonlinearity, used here in its `tanh` approximation.
- **vs.** ReLU has an exactly flat tail at zero, so an activation landing there gets exactly zero gradient forever — the **dead ReLU neuron**. GELU always has a local gradient, so there is always some adaptation.
- **Origin:** the approximation exists only because `erf` was slow in TensorFlow at the time; it was then inherited by BERT and GPT-2. There is no good reason to prefer it today — but reproducing GPT-2 exactly means using it.
- **vs.** modern models (e.g. Llama 3) have moved on again, to SwiGLU and relatives.

### 4. Porting weights, then forwarding

**Loading the state dict** — copy tensors key by key, with two exceptions.
- **How:** skip **buffers**, not parameters — e.g. `attn.bias`, which is only the causal mask. And transpose the handful of weights that come out of the TensorFlow checkpoint in the opposite layout to what PyTorch wants (a hardcoded list).
- **Why:** it is dull code, but it buys certainty: the same class can hold OpenAI's weights and your own.

**Forward pass** — input `idx` of shape (B, T), with T ≤ block size.
- **How:** build positions with `torch.arange(0, T, device=idx.device)`; add token and position embeddings (the positions broadcast across the batch, since every row shares them); run the blocks; final norm; classifier → logits of shape (B, T, vocab).
- **Why the device matters:** creating the position tensor on `idx`'s device is what stops a CPU/GPU tensor mismatch later.
- **e.g.** at every (b, t) the logits predict token t+1, and are one softmax away from probabilities.

**Sampling** — reproduce HuggingFace's pipeline behaviour by hand.
- **How:** `model.eval()`, model to device, encode the prefix with `tiktoken`'s gpt2 encoding, repeat the row to make a batch, then loop under `torch.no_grad()`: forward, keep **only the last position's logits**, softmax, **top-k = 50** (HuggingFace's default), renormalize, `multinomial`, append the new column.
- **Why top-k:** clamping everything below the 50th probability to zero keeps the model from sampling a rare token and going off the rails.
- **Gotcha:** computing logits for every position and throwing all but the last away is correct but wasteful. `no_grad` matters too — it stops PyTorch caching intermediates for a backward pass that will never come.
- 💡 **Tip:** autodetect the device — `cuda`, else `mps` (Apple silicon), else `cpu` — so the same script runs anywhere. CPU is slow but perfectly usable for the early sections.

### 5. Data, loss, and the first optimization loop

**Tiny Shakespeare** — the debugging dataset: about 1.1 M characters, roughly 338 K GPT-2 tokens.
- **Why:** the GPT-2 tokenizer compresses at roughly 3 characters per token, so a small ASCII file is a few hundred thousand tokens — enough to get off the ground, small enough to iterate on.
- **e.g.** token 198 is a newline, so you can read the tokenization by eye.

**Making (B, T) batches** — the trick is one extra token.
- **How:** load a buffer of `B*T + 1` tokens; `x = buf[:-1].view(B, T)` and `y = buf[1:].view(B, T)`. The `+1` exists because the last input token still needs a ground-truth next token.
- **How (loader):** walk the token stream in strides of `B*T`, wrapping to zero at the end. That is also "sampling without replacement until an epoch boundary" — a token is not seen again until the next epoch.

**Cross-entropy** — `F.cross_entropy(logits.view(-1, vocab), targets.view(-1))`.
- **Why the flatten:** cross entropy will not take a (B, T, vocab) input, so collapse it to (B*T, vocab) and (B*T,).
- ⚠️ **Warning:** its default reduction is **mean**. Remember that — it is exactly what breaks gradient accumulation in Part 3.

**Sanity check the initial loss** — you know the number in advance.
- **How:** at init every token should get roughly uniform probability 1/50257, and cross entropy is the negative log likelihood, so expect `-ln(1/50257) ≈ 10.82`.
- **Why:** ~11 means the initial distribution is diffuse and the network is not confidently wrong anywhere. A very different number means the initialization is broken before you have trained at all.

**AdamW** — the optimizer, in place of SGD.
- **How:** keeps two buffers per parameter, `m` and `v` (first and second moment) — something momentum-like plus something RMSProp-like, a per-element normalization that speeds up language-model training considerably.
- **vs.** AdamW is essentially Adam with its weight-decay bug fixed (decoupled decay).
- ⚠️ **Warning:** `backward()` *accumulates* (`+=`) into `.grad`, so every step must begin with `optimizer.zero_grad()`.
- **e.g.** `lr = 3e-4` is a good default for the earliest debugging.

**Overfit a single batch** — the first real test that the whole loop works.
- **How:** loop on one batch without fetching new data; the loss should crush from ~11 toward zero as the model memorizes it.
- **Then:** with a real loader, 50 steps takes the loss to roughly 6.6 — and most of that gain is just driving the logits of tokens that never occur in Shakespeare toward negative infinity.
- **Gotcha:** `module.to(device)` mutates the module, but `tensor.to(device)` returns a **new** tensor. Forgetting `buf = buf.to(device)` gives the classic "expected all tensors to be on the same device" error.

### 6. Two details GPT-2 got right that are easy to miss

**Weight tying** — `wte.weight` and `lm_head.weight` are the *same tensor*, not two tensors of the same shape.
- **How:** both are 50257 × 768; in the released checkpoint they are element-wise equal *and* share a data pointer. In code: `self.transformer.wte.weight = self.lm_head.weight`.
- **Why:** semantically similar tokens should sit near each other in the input embedding *and* should receive similar output probabilities — the same similarity structure is wanted at the bottom and the top of the network. Tying was proposed by Press & Wolf (2017) and adopted by the original Transformer paper and GPT-2.
- **e.g.** 768 × 50257 ≈ **40 M parameters saved out of 124 M — about 30 %** of the model. Both uses contribute gradient to the one shared tensor in the backward pass.

**Initialization** — read from OpenAI's released code, since the papers barely say.
- **How:** weights normal with **std 0.02**; biases explicitly **zero** (PyTorch's default is uniform, so this must be set); embeddings 0.02 (OpenAI used 0.01 for positions — close enough to ignore); LayerNorm left at PyTorch's default of scale 1, bias 0.
- **Intuition:** 0.02 is roughly a Xavier-style `1/sqrt(fan_in)` for these widths — `1/sqrt(768) ≈ 0.036`, `1/sqrt(1600) ≈ 0.025`. Hardcoding a constant is not crazy here, though a real scheme would scale with model width.

**Residual init scaling** — scale the weights of residual-output layers by `1/sqrt(N)`.
- **Why:** a residual stream only ever gets added to, so its variance grows with depth. Add 100 unit-variance vectors and the standard deviation is 10 (`sqrt(100)`); scaling each contribution by `1/sqrt(N)` puts it back at 1.
- **How:** flag the projection at the end of each sub-layer (e.g. a custom `NANOGPT_SCALE_INIT` attribute) and set its std to `0.02 * (2 * n_layer) ** -0.5`.
- **Gotcha:** `N` is **2 × n_layer**, not `n_layer`, because every layer adds to the residual stream **twice** — once from attention, once from the MLP.

### 🔑 Key terms
GPT-2 124M — 12 layers, 12 heads, 768 channels, 1024 context, 50257 vocab · block size — the maximum sequence length the model can attend over · vocab 50257 — 50,000 BPE merges + 256 byte tokens + 1 `<|endoftext|>` · wte — token embedding table, 50257 × 768 · wpe — *learned* absolute position embedding table, 1024 × 768 · decoder-only — no encoder stack and no cross-attention · pre-norm — layer norm applied before each sub-layer, leaving the residual stream clean · residual stream — the additive pathway carrying the representation through the blocks · attention as reduce — the only cross-token operation, a masked weighted sum · MLP as map — per-token computation, 768 → 3072 → 768 · GELU — smooth ReLU-like nonlinearity with no flat zero tail; GPT-2 uses the tanh approximation · dead ReLU neuron — an activation stuck in ReLU's flat region, receiving exactly zero gradient · causal mask — the buffer that blocks attention to future tokens · buffer — a registered tensor that is not a parameter · top-k sampling — keep the k most likely tokens, renormalize, sample · tiktoken — OpenAI's tokenizer library · cross-entropy — negative log likelihood; default reduction **mean** · expected init loss — `-ln(1/vocab) ≈ 10.82` · AdamW — Adam with decoupled weight decay; keeps first and second moment buffers `m`, `v` · overfit a single batch — the standard smoke test that the training loop is wired correctly · weight tying — sharing one tensor between `wte` and `lm_head`, saving ~30 % of parameters · residual init scaling — scaling residual-output weights by `1/sqrt(2 · n_layer)` to stop variance growth with depth

### 🎯 Quiz Hooks
- Q: Give the five numbers that define GPT-2 124M. → A: 12 layers, 12 heads, 768 embedding channels, 1024 block size, 50257 vocabulary.
- Q: What does 50257 decompose into? → A: 50,000 BPE merges + 256 raw byte tokens + 1 `<|endoftext|>` token (id 50256).
- Q: Why reference the GPT-3 paper when reproducing GPT-2? → A: GPT-2 released weights but almost no training detail; GPT-3 documents the hyperparameters, and the architectures are nearly the same.
- Q: What are GPT-2's two architectural changes from the original Transformer? → A: layer norms move to before each sub-layer (pre-norm), and an extra layer norm is added before the final classifier.
- Q: Why is a clean residual stream desirable? → A: addition distributes gradient equally to both branches, so the gradient reaches the tokens unchanged instead of passing through a normalization on the way.
- Q: In what sense is a Transformer a map-reduce? → A: attention is the reduce — the only place tokens communicate — and the MLP is the map, applied to each token independently.
- Q: What is the MLP's inner width in GPT-2 124M? → A: 3072, i.e. 4 × 768, with GELU between the two projections.
- Q: What problem does GELU avoid that ReLU has? → A: the dead-neuron problem — ReLU's exactly flat tail gives zero gradient forever, while GELU always has a local gradient.
- Q: Why does GPT-2 use the *approximate* (tanh) GELU? → A: purely historical — `erf` was slow in TensorFlow, so the approximation was used and inherited by BERT and GPT-2.
- Q: How do GPT-2's positional embeddings differ from the original Transformer's? → A: GPT-2 *learns* them as ordinary parameters; the original Transformer fixed them to sinusoids.
- Q: Trained position embeddings look sinusoid-like but jagged. What does the jaggedness suggest? → A: an under-trained model — more training smooths those curves out.
- Q: When porting the HuggingFace state dict, what gets skipped and what gets transposed? → A: buffers such as `attn.bias` (the causal mask) are skipped, and a hardcoded set of weights from the TensorFlow checkpoint are transposed.
- Q: In the efficient attention implementation, where do the heads go? → A: the head count is folded into the batch dimension so all heads run in parallel; the final transpose-and-view performs the concatenation.
- Q: Why must positions be created with `device=idx.device`? → A: so the position tensor lands on the same device as the input and the addition does not fail on a CPU/GPU mismatch.
- Q: What is top-k = 50 doing, and why? → A: keeping the 50 most likely tokens, zeroing and renormalizing the rest, so the model never samples a very rare token and goes off the rails.
- Q: How do you build `x` and `y` from a token stream? → A: fetch `B*T + 1` tokens, then `x = buf[:-1].view(B, T)` and `y = buf[1:].view(B, T)` — the extra token is the last position's label.
- Q: Why must logits be flattened before cross entropy? → A: `F.cross_entropy` will not accept a (B, T, vocab) input, so it becomes (B*T, vocab) against (B*T,) targets.
- Q: What loss do you expect at initialization, and why? → A: about 10.82 — `-ln(1/50257)`, the negative log likelihood of a uniform distribution over the vocabulary.
- Q: What does a ~10.8 initial loss actually tell you? → A: the initial distribution is diffuse — the model is not confidently wrong about any token yet.
- Q: What two buffers does AdamW keep per parameter, and what are they like? → A: `m` and `v`, the first and second moments — momentum-like and RMSProp-like respectively.
- Q: Why must you call `zero_grad()` every step? → A: `backward()` does `+=` into `.grad`, so gradients from the previous step would otherwise accumulate.
- Q: What is the first smoke test for a new training loop? → A: overfit a single batch — loop on one batch and watch the loss crush toward zero.
- Q: Fifty steps on Shakespeare takes the loss from ~11 to ~6.6. Where does most of that come from? → A: driving the logits of the many tokens that never appear in the dataset toward negative infinity.
- Q: Why does `buf.to(device)` behave differently from `model.to(device)`? → A: modules are moved in place; tensors are not — `.to()` returns a new tensor, so you must reassign it.
- Q: What is weight tying in GPT-2 and how do you verify it in a checkpoint? → A: `wte.weight` and `lm_head.weight` are one shared tensor — element-wise equal *and* sharing a data pointer.
- Q: Why should the input embedding and the output classifier share weights? → A: similar tokens should be near each other in embedding space and should also get similar output probabilities, so the same similarity structure is wanted at both ends.
- Q: How many parameters does weight tying save in the 124M model? → A: about 40 M of 124 M — roughly 30 %.
- Q: What initialization does OpenAI's GPT-2 code use? → A: normal with std 0.02 for weights, zeros for biases, 0.02 for embeddings, and PyTorch's default (1, 0) for LayerNorm.
- Q: Why is zero bias initialization worth writing out explicitly? → A: PyTorch's default bias init is uniform, not zero, so you only get zeros if you set them.
- Q: Why does the residual stream need `1/sqrt(N)` init scaling? → A: because it is only ever added to, its variance grows with depth — adding 100 unit-variance vectors gives std 10, and `1/sqrt(N)` puts it back at 1.
- Q: Why is N twice the number of layers? → A: each layer writes into the residual stream twice, once from attention and once from the MLP.

---

## Part 2 — Making it fast: precision, compile, kernels

**TL;DR:** The model is correct and the loop runs at **~1000 ms/step**. Six changes take it to **~93 ms**,
about **11×**, and not one of them touches the math the network computes. The theme is that training is
usually **memory-bandwidth-bound**, not FLOP-bound: the tensor cores spend most of their time waiting for
data. So the wins come from carrying fewer bits (**TF32**, then **bfloat16**), making fewer round trips to
memory (**torch.compile**'s kernel fusion, then **FlashAttention**, which does *more* FLOPs and is still
faster), and choosing sizes CUDA likes (**50257 → 50304**). Always start by asking what the hardware
offers and whether you are using it.

### 1. Read the data sheet first

**The A100 80GB SXM numbers** — what the hardware will give you, by precision.
- **How:** FP32 **19.5 TFLOPS** · TF32 **156 TFLOPS** (8×) · BF16/FP16 **312 TFLOPS** (16×).
- ⚠️ **Warning:** Nvidia's asterisked figures assume **sparsity**, which is not being used here. Read the non-sparsity column.
- **Why it matters:** PyTorch defaults *everything* — parameters and activations — to float32, and deep-learning training tolerates far less precision than that. Other workloads do not: FP64 exists on these cards for scientific computing.
- **vs.** INT8 is faster still but is for **inference**, not training: its spacing is uniform, and training wants a float representation to match the roughly normal distributions of weights and activations.

**Memory bandwidth is the real budget.**
- **Why:** capacity is not the only limit — there is a *rate* at which memory can be accessed, and many training workloads are bound by it. The tensor cores are idle much of the time simply because data cannot be fed to them fast enough.
- **e.g.** **~60 % hardware utilization is doing extremely well.** In a well-tuned run the multipliers are idle a large fraction of the time.
- **Intuition:** fewer bits per number is a double win — the arithmetic is faster *and* every byte moved is a byte that no longer has to be moved.

**Tensor core** — an instruction, not a component you call.
- **How:** it performs a small (4 × 4) matrix multiply, with configurable input, accumulate and output precisions. Any larger matmul is decomposed into these.
- **Why it dominates:** a Transformer is almost entirely matrix multiplies hiding inside `nn.Linear`. At 124M the single biggest one is the **classifier, 768 → 50257** — it dwarfs everything else in the network.

### 2. TF32: one line, ~3×

**TF32** — same range as FP32, fewer mantissa bits, entirely inside the instruction.
- **How:** keeps the sign bit and all 8 exponent bits, crops the mantissa (32 bits → 19; the last 13 are dropped). Inputs, outputs *and* the accumulate stay FP32.
- **How (code):** `torch.set_float32_matmul_precision('high')` — the default is `'highest'`, which is pure FP32.
- **Why it is nearly free:** none of your code sees it. Every tensor is still float32 and every dtype still prints as float32; the truncation happens inside the tensor-core instruction. Results get slightly more approximate and empirically you cannot tell.
- **e.g.** **1000 ms → ~333 ms**, roughly **3×** — not the 8× the data sheet promises, because all the numbers being shuttled around are *still* 32-bit. The multiply got faster; the memory traffic did not.
- **Gotcha:** requires Ampere or newer.

### 3. bfloat16: carry fewer bits everywhere

**bfloat16 vs float16** — the difference is which part of the float you sacrifice.
- **How:** BF16 keeps the sign and **all 8 exponent bits** and truncates the mantissa, so the **representable range is identical to FP32** and only precision within that range is lost.
- **vs.** FP16 *reduces the exponent range*, which is why FP16 training needs **gradient scalers** — extra state and extra complexity. FP16 came first (Volta, before Ampere), so everyone lived with scalers; BF16 arrived with Ampere and made them unnecessary.

**`torch.autocast`** — the sanctioned way to use it.
- **How:** wrap **only the forward pass and the loss** in `with torch.autocast(device_type='cuda', dtype=torch.bfloat16):`. Leave the backward pass and the optimizer step outside it, and never call `.bfloat16()` on your tensors yourself.
- **e.g.** after this, `logits.dtype` is `torch.bfloat16` while `wte.weight.dtype` is still `torch.float32` — hence "**mixed** precision".
- **How (what converts):** matmul-like operations are autocast to BF16; precision-sensitive ones — softmax, layer norms, log-softmax and loss computations — are generally left in FP32. Which is which is PyTorch's internal policy and is not documented as clearly as you would like.
- **e.g.** **~333 ms → ~300 ms.** A real gain but a small one, because the remaining bottlenecks are elsewhere.

### 4. `torch.compile`: the memory hierarchy, and kernel fusion

**`torch.compile`** — `model = torch.compile(model)`. One line, costs compile time, ~2.3× here.
- **e.g.** **~300 ms → ~130 ms.**
- **Why:** two things — it removes the Python interpreter from the forward pass, and it reduces GPU read/writes.
- **How (interpreter):** in eager mode the interpreter walks the layers one at a time, dispatching and materializing each operation with no idea what comes next. `torch.compile` sees the whole network at once and compiles it into a single object with no interpreter in the loop.
- 💡 **Tip:** treat it as on by default, and turn it off only to debug.

**The memory hierarchy** — the fact that makes fusion valuable.
- **How:** **HBM** is the tens of gigabytes of memory *off* the GPU die — roughly 2 TB/s, but expensive to reach. *On* the die there are on the order of a hundred **streaming multiprocessors (SMs)**, each with tensor cores plus units for FP64/FP32/integer work, and a small amount of memory: L2 shared across the chip, L1 and registers per SM.
- **Why:** on-chip memory totals only tens of megabytes — SRAM is expensive in silicon area — but it is lightning fast compared with a trip to HBM.
- **Intuition:** every kernel streams inputs from HBM onto the chip, computes, and writes results back. That round trip, not the arithmetic, is what usually costs you.

**Kernel fusion** — do more work per round trip.
- **e.g.** write GELU by hand as a chain of elementwise ops (cube, scale, add, tanh, scale). Unfused, each operation is its own kernel with its own HBM round trip: load the whole tensor, do one cheap thing, write it back, repeat.
- **How:** a compiler that can see the whole chain streams a chunk in once, performs *every* elementwise operation while it sits on-chip, and writes back a single time.
- **Why:** the elementwise arithmetic was never the cost. The traffic was.

### 5. FlashAttention: more FLOPs, less traffic

**FlashAttention** (Dao et al., Stanford, 2022) — a fused attention kernel that `torch.compile` cannot find.
- **Why not found:** it is not a mechanical fusion of the four lines you wrote; it requires an **algorithmic rewrite** of how attention is computed.
- **How:** the T × T attention matrix is **never materialized** — never written to or read from HBM at all. That matrix is enormous: per head, per batch element, 1024 × 1024 ≈ **a million numbers**.
- **How (the trick):** the **online softmax** — running statistics (a max `m` and a normalizer `l`) that let a softmax be evaluated incrementally, without having all its inputs in hand at once.
- **Origin:** the online-softmax paper came out of **Nvidia in 2018**, four years before FlashAttention, and correctly hypothesized that fewer memory accesses would improve softmax performance on real hardware. It took Stanford to carry it into a full fused attention kernel.
- **e.g.** FlashAttention does **more FLOPs** than the naive version and is cited as up to **7.6× faster**, because it avoids the expensive part: loads and stores to HBM. FLOP counts are not runtime.
- **How (code):** replace the four attention lines with `F.scaled_dot_product_attention(q, k, v, is_causal=True)`. Loss stays identical up to floating-point noise.
- **e.g.** **~130 ms → ~96 ms**, roughly a 27 % improvement. FlashAttention-2 adds more on top.

### 6. Nice numbers

**Ugly numbers cost real time** — CUDA works in powers of two.
- **Why:** kernels are written in terms of **block tiles** — chunks of 16, 32, 64, 128. When your size does not divide evenly, a separate boundary kernel handles the remainder, and those clean-up passes can be very inefficient.
- **How:** scan the code for odd sizes and primes. 1024, 768, 64, 128, 256 are fine; **50257 is odd and has almost no powers of two in it** — the worst number in the config.
- **e.g.** pad the vocabulary to **50304**, which divides by 8, 16, 32, 64 and 128.
- **e.g.** GPT-2 XL's `n_head = 25` is another ugly number, and one that caused genuine trouble when optimizing kernels.

**Why padding the vocab is harmless.**
- **How:** the extra embedding rows are never indexed, because the tokenizer only emits ids up to 50256. Through weight tying the classifier does gain extra output dimensions, so the network has to learn to drive those logits to negative infinity — but that is exactly what it already does for the thousands of real tokens that never occur in the data.
- **Cost:** slightly more memory and **more** FLOPs — and it runs **faster** anyway.
- **e.g.** **~96 ms → ~93 ms**, about 4 % on a PyTorch nightly. On PyTorch 2.3.1 and earlier the same change was worth something like **30 %**.

**Timing GPU code** — the CPU only queues work.
- **How:** call `torch.cuda.synchronize()` before reading the clock, or you will time how fast the CPU can enqueue kernels rather than how fast the GPU finishes them.
- **Gotcha:** the first iteration is often slower — PyTorch is still allocating buffers and initializing state. Do not include it in a benchmark.
- 💡 **Tip:** on out-of-memory, cut the micro-batch — 32 → 16 → 8 → 4. Keep it a power-of-two-friendly number; never something like 17.

### 🔑 Key terms
FP32 — PyTorch's default dtype for parameters and activations; 19.5 TFLOPS on an A100 · TF32 — tensor-core format keeping FP32's sign and exponent, mantissa cropped to 19 bits total; 8× on paper, internal to the instruction · bfloat16 — 16-bit float keeping FP32's full exponent range, mantissa truncated; **no gradient scaler needed** · float16 — 16-bit float with *reduced range*, which is why it needs gradient scalers · gradient scaler — the extra machinery FP16 training needs to keep gradients in range · INT8 — uniformly spaced integer format for inference, not training · sparsity asterisk — Nvidia's higher quoted numbers assume sparsity · memory-bandwidth-bound — limited by the rate of data movement, not arithmetic · tensor core — the instruction performing a small (4 × 4) matrix multiply · HBM — the off-die high-bandwidth memory, tens of GB, ~2 TB/s, expensive to reach · SM — streaming multiprocessor, the on-die compute unit; on the order of a hundred per A100 · L1/L2/registers — the small, fast on-chip memory, tens of MB in total · `set_float32_matmul_precision('high')` — the one line that enables TF32 · `torch.autocast` — mixed-precision context manager; wrap the forward and loss only · mixed precision — activations in BF16, parameters still FP32 · `torch.compile` — whole-graph compiler; removes the Python interpreter and fuses kernels · kernel fusion — performing several operations in one on-chip pass instead of one HBM round trip each · FlashAttention — fused attention kernel that never materializes the T × T matrix; more FLOPs, less traffic · online softmax — incremental softmax via running `m` and `l`; Nvidia, 2018 · `scaled_dot_product_attention` — the PyTorch call that dispatches to FlashAttention · block tile — the power-of-two chunk size CUDA kernels are written around · boundary kernel — the inefficient clean-up pass for a size that does not divide evenly · 50304 — the padded vocabulary size, divisible by 128 · `torch.cuda.synchronize()` — wait for queued GPU work before timing

### 🎯 Quiz Hooks
- Q: What are the A100's FP32, TF32 and BF16 throughput figures? → A: 19.5, 156 and 312 TFLOPS — 8× and 16× over FP32.
- Q: What does Nvidia's asterisk on the highest numbers mean? → A: they assume sparsity, which is not used here — read the non-sparsity column.
- Q: Why is INT8 for inference and not training? → A: its spacing is uniform, while training needs a float format to match the roughly normal distributions of weights and activations.
- Q: What does "memory-bandwidth-bound" mean in practice? → A: the tensor cores are idle much of the time because data cannot be loaded fast enough; the limit is data movement, not arithmetic.
- Q: What counts as good hardware utilization on a training run? → A: around 60 % is doing extremely well.
- Q: What is a tensor core, precisely? → A: an instruction in the GPU architecture that performs a small (4 × 4) matrix multiply; larger matmuls decompose into it.
- Q: Which single matrix multiply dominates GPT-2 124M? → A: the final classifier, 768 → 50257.
- Q: What exactly does TF32 truncate, and what stays FP32? → A: it crops mantissa bits (leaving 19 of 32); inputs, outputs and the accumulate all remain FP32.
- Q: Why is TF32 described as free? → A: it is internal to the tensor-core instruction — every tensor stays float32 and no user code changes.
- Q: What one line enables TF32? → A: `torch.set_float32_matmul_precision('high')`.
- Q: TF32 promises 8× but delivers about 3×. Why? → A: the workload is still memory-bound — all the numbers being moved are still 32-bit, so only the multiply got faster.
- Q: What does bfloat16 sacrifice, and what does it keep? → A: it truncates the mantissa but keeps the full FP32 exponent range, so precision drops and range does not.
- Q: Why does FP16 need gradient scalers when BF16 does not? → A: FP16 reduces the exponent range, so values fall out of representable range without rescaling; BF16 keeps FP32's range.
- Q: What should `torch.autocast` wrap, and what must stay outside it? → A: the forward pass and the loss only — leave the backward pass and the optimizer step out, and don't cast tensors by hand.
- Q: After autocast, what dtype are the logits and what dtype are the parameters? → A: logits are bfloat16, parameters are still float32 — that is what "mixed" means.
- Q: Which operations does autocast tend to leave in FP32? → A: precision-sensitive ones — softmax, layer norms, log-softmax and loss calculations.
- Q: What two things does `torch.compile` do to make code faster? → A: it removes the Python interpreter from the forward pass and reduces GPU read/writes through kernel fusion.
- Q: Why can a compiler fuse operations that eager PyTorch cannot? → A: eager mode executes one op at a time with no knowledge of what follows; the compiler sees the whole graph and can plan.
- Q: What is HBM, and how does it compare with on-chip memory? → A: the off-die high-bandwidth memory — tens of gigabytes at roughly 2 TB/s, versus tens of megabytes on-chip that are far faster to reach.
- Q: Describe the round trip an unfused elementwise chain pays for. → A: each operation loads the tensor from HBM, does one cheap thing, and writes it back — one full round trip per operation.
- Q: What does kernel fusion actually save? → A: memory traffic — one trip instead of many, with all the elementwise work done while the chunk is on-chip.
- Q: Why can't `torch.compile` discover FlashAttention? → A: it is an algorithmic rewrite of attention, not a mechanical fusion of the operations as written.
- Q: What does FlashAttention refuse to materialize, and how big is it? → A: the T × T attention matrix — about a million numbers per head per batch element at T = 1024.
- Q: FlashAttention does more FLOPs and runs faster. What does that teach? → A: FLOP count is not runtime; the memory access pattern is what dominates.
- Q: What trick makes FlashAttention possible, and where did it come from? → A: the online softmax, which evaluates a softmax incrementally using running `m` and `l` — published by Nvidia in 2018, four years earlier.
- Q: What PyTorch call gets you FlashAttention? → A: `F.scaled_dot_product_attention(q, k, v, is_causal=True)`.
- Q: Why do ugly tensor sizes run slowly on a GPU? → A: kernels are written around power-of-two block tiles, so a size that does not divide evenly triggers inefficient boundary kernels for the remainder.
- Q: What is the ugliest number in the GPT-2 config, and what is it changed to? → A: the vocabulary size 50257, padded up to 50304, which divides by 128.
- Q: Padding the vocabulary adds parameters and FLOPs. Why is that a win? → A: the added rows are never indexed and the extra logits just get driven to negative infinity like other unused tokens — and the nicer shape makes the kernels faster anyway.
- Q: How much did the 50304 change buy? → A: about 4 % on a PyTorch nightly, and something like 30 % on 2.3.1 and earlier.
- Q: Why call `torch.cuda.synchronize()` when timing? → A: the CPU only queues work for the GPU, so without it you time enqueueing rather than execution.
- Q: Why should the first iteration be excluded from a benchmark? → A: PyTorch is still allocating buffers and initializing state on that step, so it is unrepresentatively slow.
- Q: List the speed sequence and its costs in one line. → A: 1000 ms FP32 → 333 TF32 → 300 BF16 → 130 compile → 96 FlashAttention → 93 padded vocab, roughly 11× and no change to the math.

---

## Part 3 — Hyperparameters, gradient accumulation, and eight GPUs

**TL;DR:** With the speed work done, the changes turn **algorithmic**. Copy GPT-3's documented settings:
AdamW **betas (0.9, 0.95)**, eps **1e-8**, **global gradient-norm clipping at 1.0**, a **linear warmup then
cosine decay to 10 %** of a max LR of **6e-4**, and **weight decay 0.1** applied only to 2D tensors. Then
solve the two scaling problems. GPT-3's batch size for this model is **0.5 M tokens** and your GPU fits
16 K, so **gradient accumulation** runs 32 forward/backward passes before one optimizer step — with one
easy-to-miss `loss / grad_accum_steps` normalization, without which your gradients are silently wrong.
Then **DDP** puts eight GPUs on it: one process per GPU, each on its own slice of the data, gradients
**all-reduced to their average** at the end of the backward pass. Result: **~1.5 M tokens/second**.

### 1. Copying GPT-3's optimizer settings

**Why GPT-3's table:** GPT-2's paper is vague about optimization and its released code is inference-only, with barely any hyperparameters in it. GPT-3's paper is far more concrete, and the architectures differ mainly in context length (1024 → 2048).

**AdamW settings** — `betas=(0.9, 0.95)`, `eps=1e-8`.
- **Gotcha:** PyTorch's default betas are **(0.9, 0.999)**, so beta2 must be changed. The eps default already matches.

**Gradient clipping** — clip the **global norm** of all gradients to 1.0.
- **How:** `norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)`, called **after `backward()` and before `step()`**. It squares every gradient element across every parameter, sums, takes the square root — the length of one giant gradient vector — and scales everything down if that exceeds 1.0.
- **Why:** an unlucky batch can produce a huge loss and therefore a huge gradient, which shocks the model and destabilizes the optimization. Clipping bounds the damage. It is admittedly a patch over deeper issues, and people use it anyway.
- 💡 **Tip:** log the returned norm. It is high at the start (around 30 on the first steps) and settles below 1; **climbing** means destabilization and a **spike** means something is wrong. Early instability is normal — the model is random and is mostly learning output-token biases.

**Learning-rate schedule** — linear warmup, then cosine decay to 10 % of the maximum.
- **How (GPT-3's actual numbers):** warm up over the first **375 M tokens**; cosine-decay to **10 %** of the max over the first **260 B tokens** of a 300 B-token horizon, then continue at 10 %.
- **How (max LR):** GPT-3's table gives **6e-4** for the 12-layer/768 model ("GPT-3 Small", the GPT-2 124M shape) — double the 3e-4 debugging default. The pattern across the table is that **bigger models train at lower learning rates and larger batch sizes**.
- **How (code):** compute the LR for the step, then set it by iterating `optimizer.param_groups` and assigning `group['lr']` — there can be several groups even when you only made one.
- **Gotcha:** warm up from a *small* value, not exactly zero — a step at LR 0 does nothing, hence the `it + 1`.
- **vs.** PyTorch ships cosine schedulers; hand-writing five lines you fully understand is a defensible style choice, and which schedule is best remains an open research question.

**Weight decay 0.1** — a small amount of regularization, applied selectively.
- **Gotcha:** PyTorch's AdamW defaults to **0.01**, ten times lower than GPT-3's 0.1.
- **How:** split parameters into two groups by dimensionality. **Decay tensors with 2+ dimensions** — matmul weights and embeddings. **Do not decay 1D tensors** — biases and LayerNorm scales and offsets.
- **e.g.** in this model that is 50 decayed tensors versus 98 non-decayed ones holding only ~100 K parameters, so nearly all parameters are decayed.
- **Intuition:** pulling all the weights down forces the network to spread work across more channels rather than let any single weight grow large — a gravity on the weights.
- ⚠️ **Warning:** the relationships between weight decay, learning rate, batch size and the Adam betas are deep optimization-literature territory. Copying a known-good set is the honest move; inventing one is not.

**Fused AdamW** — `fused=True`.
- **How:** guard it with `inspect.signature`, since older PyTorch versions have no such keyword. It is not the default because it was new and PyTorch wanted it to season.
- **Why:** instead of a Python loop launching a kernel per parameter tensor, one fused kernel updates all of them — much less launch overhead.
- **e.g.** ~93 ms → **~90 ms**.

### 2. Gradient accumulation

**The problem:** GPT-3's batch size for this model size is **0.5 M tokens**. At T = 1024 that is ~488 rows, and the GPU will not hold it. But batch size is coupled to the learning rate and the other hyperparameters, so you cannot just use a smaller one and keep the rest.

**Gradient accumulation** — simulate any batch size serially.
- **How:** pick a **total batch size** in tokens — **2**\*\***19 = 524,288**, a nice number near 0.5 M. Pick a **micro-batch** that fits: B = 16, T = 1024 = 16,384 tokens. Then `grad_accum_steps = 524288 / 16384 = 32`: run 32 forward/backward passes, letting `.grad` accumulate, and take **one** optimizer step.
- **Why it works:** `backward()` already does `+=` into `.grad`. Accumulating over micro-batches is arithmetically the same as one big batch — once the normalization is fixed.
- **Consequence:** the micro-batch becomes a **pure performance knob**. Bigger GPU, use 32; tiny GPU, use 4. The optimization trajectory is identical up to floating-point error.

⚠️ **Warning: the normalization bug.** `F.cross_entropy`'s default reduction is **mean**, but accumulating gradients corresponds to a **sum** over micro-batches — so the `1/N` factor is lost and every gradient is too large by a factor of `grad_accum_steps`.
- **How to see it:** a four-example regression with MSE loss. One batch of four gives one gradient; four accumulation steps of one example each give a *different* gradient — because each single-example loss carries no `1/4`.
- **The fix:** `loss = loss / grad_accum_steps` inside the micro-step loop, so each scaled loss contributes its share and the sum recovers the mean.
- **Then:** the two gradients match exactly.

**Reporting the loss** — you cannot just print `loss`; that is only the final micro-step.
- **How:** keep `loss_accum`, adding `loss.detach()` each micro-step — detaching so you are tracking values, not extending the autograd graph.
- **Also:** tokens processed per step is now `B * T * grad_accum_steps` (and later × world size).
- **e.g.** 32 micro-steps at ~100 ms each makes a step roughly 3 seconds on one GPU.

### 3. DistributedDataParallel

**DDP** — eight GPUs, eight processes, one script.
- **How (launch):** `torchrun --standalone --nproc_per_node=8 train_gpt2.py`. `torchrun` runs eight copies and sets the environment variables **RANK**, **LOCAL_RANK** and **WORLD_SIZE** so each copy can discover which one it is.
- **How (ranks):** every process runs the *same* code with the same seeds; the only difference is its rank. `WORLD_SIZE` is 8, `RANK` is 0–7. **LOCAL_RANK** is the GPU index *within a node* and only matters in multi-node runs.
- **How (device):** set the device from the local rank, so no two processes collide on a GPU.
- **How (master):** define `master_process = (ddp_rank == 0)` and guard all printing, logging and checkpointing with it — otherwise every line appears eight times. The other ranks are compute assistants.
- **vs.** avoid the legacy `DataParallel`; DDP is the current mechanism.
- 💡 **Tip:** keep the single-GPU path working by defaulting rank 0, world size 1, master true.

**Wrapping the model** — `model = DDP(model, device_ids=[ddp_local_rank])`.
- **Gotcha:** after wrapping, `model.configure_optimizers` no longer exists. Keep `raw_model = model.module` and call your own methods on that.
- **How (what DDP does):** the forward pass is unchanged. At the end of the **backward** pass it performs an **all-reduce**: it averages each gradient across all ranks and deposits that average on every rank. It also overlaps that communication with the still-running backward pass, which is why it is efficient.

**Gradient accumulation × DDP** — do not synchronize every micro-step.
- **Why:** all-reducing after each of 32 micro-steps is pure waste; you only need the average once, on the last one.
- **How (official):** the `no_sync()` context manager, which requires duplicating your forward/backward code.
- **How (used here):** set `model.require_backward_grad_sync = (micro_step == grad_accum_steps - 1)` directly — the same internal flag `no_sync` toggles. Less pretty in principle, no code duplication, and it could break if PyTorch renames the flag.

**The loss also needs reducing** — DDP averages *gradients*, nothing else.
- **How:** `dist.all_reduce(loss_accum, op=dist.ReduceOp.AVG)`, so the number the master prints is the loss across all ranks rather than its own slice.

**The data loader must stride by rank** — otherwise all eight GPUs train on identical data.
- **How:** start at `B * T * process_rank`, and advance by `B * T * num_processes` instead of `B * T`. With rank 0 and one process, this reduces exactly to the old loader.

**Cleanup:** call `destroy_process_group()` before exiting, or DDP complains that the process group was not destroyed.

**The arithmetic with 8 GPUs:** 16 × 1024 × 8 = **131,072** tokens per forward/backward, so `grad_accum_steps` drops from 32 to **4**. Throughput reaches about **1.5 M tokens/second**.
- **Gotcha:** the 1-GPU and 8-GPU runs will not print identical numbers, for a boring reason — the loader wraps at different points, so the batches differ. Shrink the total batch size and the numbers line up.
- **e.g.** with fixed seeds, all eight processes build the same model and `torch.compile` compiles it eight times in parallel. That is fine, just surprising.

### 🔑 Key terms
betas (0.9, 0.95) — GPT-3's AdamW momentum terms; PyTorch defaults to (0.9, 0.999) · global gradient-norm clipping — scale all gradients down so their combined norm ≤ 1.0, applied after backward and before step · gradient norm as a diagnostic — high at init (~30), settles below 1; climbing or spiking means instability · warmup — linear ramp of the learning rate from near zero; GPT-3 used 375 M tokens · cosine decay — smooth decay of the LR to 10 % of maximum over 260 B of a 300 B-token horizon · 6e-4 — GPT-3's max LR for the 12-layer/768 model · `param_groups` — the list you iterate to set a learning rate in PyTorch · weight decay 0.1 — GPT-3's setting; PyTorch's AdamW default is 0.01 · decay/no-decay split — decay 2D+ tensors (matmuls, embeddings), not 1D ones (biases, LayerNorm) · fused AdamW — one kernel updating all parameters instead of one per tensor · total batch size 2\*\*19 — 524,288 tokens, the nice-number stand-in for GPT-3's 0.5 M · micro-batch — what actually fits in one forward/backward; a performance knob only · grad_accum_steps — total batch ÷ (B · T · world size) · the mean/sum bug — accumulation sums losses while cross entropy means them; fix with `loss / grad_accum_steps` · loss_accum — the detached running loss, since only the last micro-step's loss is otherwise visible · DDP — DistributedDataParallel: one process per GPU, gradients averaged by all-reduce · torchrun — the launcher that spawns the processes and sets RANK/LOCAL_RANK/WORLD_SIZE · rank vs local rank — global process index vs GPU index within a node · master process — rank 0, which does printing, logging and checkpointing · all-reduce — collective that combines a value across ranks and gives every rank the result · `require_backward_grad_sync` — the internal DDP flag that suppresses the all-reduce until the last micro-step · `ReduceOp.AVG` — the reduction used to average the reported loss across ranks · rank-strided loader — start at `B·T·rank`, advance by `B·T·world_size` · `destroy_process_group()` — the required cleanup call

### 🎯 Quiz Hooks
- Q: Why do GPT-2's hyperparameters have to come from the GPT-3 paper? → A: GPT-2's paper is vague on optimization and its released code is inference-only; GPT-3 documents the settings and the architectures are nearly identical.
- Q: Which AdamW default has to be changed to match GPT-3? → A: beta2 — PyTorch defaults to 0.999, GPT-3 uses 0.95 (eps 1e-8 already matches).
- Q: What does global gradient-norm clipping compute? → A: the norm of every gradient element across all parameters treated as one vector, scaled down if it exceeds 1.0.
- Q: Where in the step does clipping go? → A: after `backward()` and before `optimizer.step()`.
- Q: Why clip gradients at all? → A: an unlucky batch can give a huge loss and a huge gradient that shocks the model; clipping bounds how much any one batch can move it.
- Q: What does the gradient norm look like over a healthy run? → A: high early — around 30 at initialization — then settling below 1. Climbing or spiking norms signal instability.
- Q: Why is the gradient norm large in the first few steps? → A: the model is random, so there is a burst of easy learning, mostly of output-token biases.
- Q: Describe GPT-3's learning-rate schedule in numbers. → A: linear warmup over the first 375 M tokens, then cosine decay to 10 % of max over the first 260 B of a 300 B-token horizon.
- Q: What max LR does GPT-3 list for the GPT-2 124M shape? → A: 6e-4 — twice the 3e-4 used for debugging.
- Q: What pattern does GPT-3's hyperparameter table show across model sizes? → A: bigger models are trained with lower learning rates and larger batch sizes.
- Q: How do you actually set the learning rate in PyTorch? → A: iterate `optimizer.param_groups` and assign `group['lr']`, since there can be several groups.
- Q: Why not warm up from exactly zero? → A: a step at learning rate zero does nothing, so the schedule starts at a small nonzero value.
- Q: What weight decay does GPT-3 use, and what is PyTorch's default? → A: 0.1 versus AdamW's default of 0.01 — ten times lower.
- Q: Which parameters get weight decay and which do not? → A: 2D and higher tensors (matmul weights, embeddings) are decayed; 1D tensors (biases, LayerNorm scales and offsets) are not.
- Q: What is the intuition for weight decay as regularization? → A: it pulls all weights down, forcing the network to distribute work across more channels instead of letting one weight dominate.
- Q: What does `fused=True` on AdamW change, and why guard it? → A: it replaces a per-tensor Python update loop with a single kernel; guard with `inspect.signature` because older PyTorch lacks the argument.
- Q: Why can't you simply set batch size to GPT-3's 0.5 M tokens? → A: at T = 1024 that is ~488 rows and will not fit in GPU memory, but the batch size is coupled to the learning rate and cannot be freely lowered.
- Q: What total batch size is used, and why that number? → A: 2\*\*19 = 524,288 tokens — close to 0.5 M and full of powers of two.
- Q: How is `grad_accum_steps` computed? → A: total batch size ÷ (B × T × world size) — 524,288 ÷ 16,384 = 32 on one GPU.
- Q: What makes gradient accumulation work at all, mechanically? → A: `backward()` accumulates into `.grad` with `+=`, so many small backward passes sum to the big batch's gradient.
- Q: After adding gradient accumulation, what does micro-batch size affect? → A: only speed and memory — the optimization is the same up to floating-point error.
- Q: What is the subtle bug in naive gradient accumulation? → A: cross entropy reduces by **mean**, but accumulation sums the micro-batch losses, so the `1/N` normalizer is lost and gradients come out too large.
- Q: How is the accumulation bug fixed? → A: divide the loss by `grad_accum_steps` inside the micro-step loop.
- Q: How would you demonstrate the bug in five lines? → A: a four-example MSE regression — one batch of four versus four accumulation steps of one gives different gradients until the loss is scaled.
- Q: Why keep a `loss_accum` and why detach it? → A: printing `loss` shows only the last micro-step; detaching tracks the value without extending the autograd graph.
- Q: What does `torchrun --standalone --nproc_per_node=8` do? → A: launches eight copies of the script, one per GPU, and sets RANK, LOCAL_RANK and WORLD_SIZE in each.
- Q: What is the only difference between the eight DDP processes? → A: their rank — the code, the seeds and the computation are otherwise identical.
- Q: Rank versus local rank? → A: rank is the global process index; local rank is the GPU index within a node and only matters in multi-node runs.
- Q: What is the master process for? → A: it is rank 0, and it does the printing, logging and checkpointing so those do not happen eight times.
- Q: What does DDP do to the forward and backward passes? → A: the forward is unchanged; at the end of the backward it all-reduces the gradients to their average and gives every rank that average, overlapping the communication with the backward pass.
- Q: Why must gradient synchronization be suppressed during accumulation? → A: all-reducing after each of 32 micro-steps wastes communication — you only need the average on the last one.
- Q: Two ways to suppress it? → A: the sanctioned `no_sync()` context manager, or setting `require_backward_grad_sync` to true only on the final micro-step.
- Q: DDP averages gradients. What else needs averaging, and how? → A: the reported loss — `dist.all_reduce(loss_accum, op=dist.ReduceOp.AVG)`.
- Q: What breaks after wrapping the model in DDP, and what is the fix? → A: your own methods such as `configure_optimizers` are hidden; keep `raw_model = model.module` and call them there.
- Q: How does the data loader avoid giving every GPU the same data? → A: it starts at `B*T*rank` and advances by `B*T*world_size`.
- Q: With 8 GPUs at B = 16, T = 1024, what is `grad_accum_steps`? → A: 4 — 16 × 1024 × 8 = 131,072 tokens per forward/backward, into a 524,288-token total batch.
- Q: Why don't 1-GPU and 8-GPU runs print identical losses? → A: the data loader wraps at different boundaries, so the batches differ; shrink the total batch size and the numbers converge.
- Q: What must be called before the script exits under DDP? → A: `destroy_process_group()`.

---

## Part 4 — Data, evaluation, and the overnight run

**TL;DR:** Tiny Shakespeare is exhausted, so swap in a real dataset: the **10 B-token sample of
FineWeb-Edu**, pre-tokenized into **100 shards of 100 M tokens** as `uint16`, shard 0 held back for
validation. At 524,288 tokens a step that is **19,073 steps ≈ 1 epoch ≈ 1.7 hours** on 8×A100 at
**~1.5 M tokens/s**. Validation loss alone cannot tell you whether you matched GPT-2 — it is measured on
your own data distribution — so add **HellaSwag**, scored the way a small model can actually be scored: as
**token completion**, picking the ending with the lowest average loss. Result: one epoch on **10 B tokens
beats the released GPT-2 124M** (which saw 100 B), and four epochs on ~40 B tokens reaches **~33.2 %**,
approaching GPT-3 124M's number. Roughly **10× the token efficiency** — for several reasons, none of them
certain.

### 1. What these models were actually trained on

**WebText (GPT-2)** — outbound links from Reddit with at least 3 karma; 45 M links, **40 GB of text**. Never released; **OpenWebText** is a community reproduction attempt.

**GPT-3's mixture** — Common Crawl plus WebText2, books and Wikipedia. Also never released.
- ⚠️ **Warning:** Common Crawl alone is a poor dataset — a genuinely random slice of the internet, dominated by ad spam, stray tables, numbers and stock tickers. There is good material in it, which is why people go to great lengths to filter it. A typical mixture might be ~50 % Common-Crawl-derived tokens with curated sources layered on.

**What you would use today:** RedPajama (and its cleaned, de-duplicated **SlimPajama** subset), **C4**, plus GitHub, books, arXiv, Wikipedia and StackExchange.

**FineWeb / FineWeb-Edu** — the dataset used here.
- **How:** FineWeb is high-quality filtered Common Crawl at **15 T tokens**. **FineWeb-Edu** filters it for educational content — **1.3 T tokens** of educational and 5.4 T of high-educational material — with the judging done automatically by **Llama-3-70B**.
- **Why:** training on educational content scores well on their metrics, and the **sample-10BT** subset is empirically enough to get close to GPT-2 124M performance while staying easy to work with.

### 2. Preprocessing into shards

**The pre-tokenization script** — download, tokenize, write shards, once.
- **How:** each document's token list **begins with `<|endoftext|>` (50256)** as the document delimiter — despite the name, it is what *starts* a document here.
- **How (dtype):** save as **`np.uint16`**, since 2\*\*16 − 1 = 65,535 and GPT-2's maximum token id (50256) is comfortably below it. Half the bytes of uint32, for free.
- **How (sharding):** **100 shards of exactly 100 M tokens** = 10 B total. **Shard 0 is the validation shard**; the rest are training. One enormous file is awkward to handle on disk; equal shards are not.
- **e.g.** multiprocessed, it takes roughly half an hour.
- **Gotcha:** use integer division when computing shard indices — a float index is a silent Python-3 trap.

**The loader gains a shard dimension** — track `current_shard` as well as `current_position`, load the `uint16` array and convert to `torch.long` (what the embedding layers expect), and advance to the next shard when one is exhausted. A `split` argument selects `train` or `val`, and a `reset()` method rewinds it — needed for evaluation.

**Run arithmetic** — where every number in the config comes from.
- **How:** 10 B tokens ÷ 2\*\*19 per step = **19,073 steps** for one epoch. GPT-3's 375 M-token warmup ÷ 2\*\*19 = **715 warmup steps** — faithful, and far more conservative than necessary (~100 would do).
- **e.g.** with micro-batch **64** on 8 GPUs, 64 × 1024 × 8 = 524,288 — exactly the total batch, so **no gradient accumulation at all**. ~330 ms/step × 19,073 ≈ **1.7 hours**.

### 3. Validation, sampling, checkpoints

**Validation loss** — every 100 (later 250) steps: `model.eval()`, reset the val loader, accumulate loss over ~20 batches under `no_grad`, print. Same logic as the training loop minus `backward()`.
- **Why, given effectively infinite data:** train and validation loss should track closely on a single epoch, so it is not primarily an overfitting alarm here. It matters (a) as a comparison point — you can evaluate the *released* GPT-2 124M on the same validation shard and see where you stand, and (b) the moment you train for multiple epochs, when memorization becomes real.
- ⚠️ **Warning:** it is **not a fair comparison**. GPT-2 was trained on a very different distribution, so evaluating it on FineWeb-Edu's validation split flatters your model. Useful cross-check, not a verdict.

**Sampling during training** — generate a few completions every 250 steps.
- **How:** use a **separate `torch.Generator`**, seeded differently per rank, and pass it to `multinomial`, so sampling never perturbs the global RNG state that training depends on.
- **e.g.** at step 1,000 the output is still garble; by 10,000 the completions are recognizably about language models; after the overnight run they are visibly more coherent.
- **Gotcha:** in this version `torch.compile` broke both generation and the HellaSwag eval, so compile had to be turned off to get samples — a real, unresolved trade-off between speed and observability.

**Checkpointing** — save the model `state_dict` every 5,000 steps from the master process.
- **Gotcha:** the model alone is enough to *evaluate* but not to **resume**. Resuming also needs the **optimizer** state dict (Adam's `m` and `v`) and the RNG state, or you are not continuing the same optimization.
- **Why bother:** so you can evaluate more carefully later with proper infrastructure — e.g. Eleuther's **lm-evaluation-harness** across math, code and other languages.

### 4. HellaSwag

**HellaSwag** (2019) — a 4-way sentence-completion benchmark, ~10,000 examples.
- **How:** a shared context plus four endings, exactly one of which is a natural continuation. Sentences are sourced from **ActivityNet** and **WikiHow**, giving broad coverage of everyday world knowledge.
- **How (adversarial):** the wrong endings are not random sentences — they are **generated by language models and filtered to be hard for models and easy for humans**.
- **e.g.** at publication: **humans ~95 %, best models ~48 %**. Today models are at **~96 %** — the benchmark is effectively solved, and the last few percent are probably dataset errors.
- **Why use it anyway:** it is **smooth** and gives **early signal**. A small model starts at the 25 % chance level and creeps up — 25, 26, 27 — so you see progress long before a harder eval would register anything. It is also old enough that comparison numbers exist everywhere. GPT-2's paper does not use it; **GPT-3's paper does**, so there are published numbers per model size.

**Scoring it with a small model** — you cannot ask for "A, B, C or D".
- **Why:** models this small do not grasp the convention of associating a label with an option. You have to present the task in its **native form: token completion**.
- **How:** build a batch of **4 rows**, each the shared context followed by one ending, padded to the longest; carry a **mask** marking which tokens are the option (padding is masked out). Compute the cross-entropy loss of predicting each next token and pick the row with the **lowest average loss** over the option tokens — equivalently the highest average probability.
- **vs.** the *easier* format shows the model all four options at once before it chooses. Only bigger models can use that, so a small model is somewhat handicapped here — it sees one ending at a time and must let the right one win on probability alone.
- **e.g.** reference numbers from this script: **GPT-2 124M = 29.55 %**, GPT-2 XL ≈ 49 %, chance = 25 %. **29.55 % is the number to beat.**
- **Gotcha:** Eleuther's harness reports slightly different figures, possibly because it uses the multiple-choice format.
- **How (distributed):** each process takes the examples where `i % world_size == rank`, then the counts are packed into tensors and `all_reduce`d with **SUM** before the master logs the accuracy.

### 5. Results, and the honest caveats

**One epoch, 10 B tokens (~1.7 h on 8×A100):** validation loss goes **below** the released GPT-2 124M checkpoint's loss on the same split, and HellaSwag climbs from 25 % **past 29.55 %**. GPT-2 saw **100 B** tokens — so this is roughly **10× the token efficiency**.

**Four epochs, ~40 B tokens (overnight, ~8 h):** HellaSwag reaches **~33.24 %**, close to but not quite **GPT-3 124M**, which trained on **300 B** tokens — again about 10×.

**Why the efficiency gain? Several candidates, no certainty:**
- **Narrower distribution.** FineWeb-Edu is English-only with little math or code. GPT-2 spent capacity on multilingual text, math and code — capacity that does not help on this eval.
- **Possible contamination.** HellaSwag is five years old; some of it may have made it into the training data. HuggingFace used HellaSwag as an eval for FineWeb-Edu, so presumably decontaminated it, but you cannot be certain — and if it leaked, you are reading a training curve, not a validation curve.
- **Better data per token.** WebText was built very early in the LLM era; de-duplication and quality filtering have improved a great deal since, so each token may simply be worth more.

**Known defects in this run — worth more than the results:**
- **A periodic ripple in the loss curve, once per epoch.** Suspected cause: the FineWeb-Edu 10 B sample is not shuffled, and the loader walks tokens in fixed order from the start every epoch, inheriting the dataset's own ordering.
- **The fix:** permute documents within each shard, and permute the shards, on every epoch. Documents are currently glued together in one fixed sequence separated by `<|endoftext|>`; their order is a spurious correlation the model should not be able to lean on.
- **The learning rate is probably too low.** Reports suggest the max LR can be pushed roughly **3×** higher and train faster — GPT-3's inherited hyperparameters are conservative.
- **To be truly faithful to GPT-3:** set T = **2048** and halve the micro-batch to **32**, keeping ~0.5 M tokens per step.

**This is pre-training only.** The result **dreams documents** — it predicts next tokens and you cannot converse with it. Turning it into a chat model is **supervised fine-tuning (SFT)**: swap in a conversational dataset with user/assistant structure and keep training, filling in the user tokens and sampling the assistant tokens. Conceptually a small change; the pre-training is the expensive part.

**llm.c** — the same training written directly in C/CUDA, with the PyTorch nanoGPT as its reference implementation.
- **e.g.** run side by side on one GPU they print **identical losses and gradient norms**, with llm.c faster (~223 K vs ~185 K tokens/s in the demo), quicker to start and lighter on memory.
- **vs.** PyTorch is a general framework; llm.c is a direct, specialized implementation of exactly GPT-2/GPT-3 training. Not a like-for-like comparison, and the PyTorch side may not have been fully squeezed.

### 🔑 Key terms
WebText — GPT-2's unreleased dataset: Reddit outbound links with ≥3 karma, 45 M links, 40 GB · OpenWebText — community reproduction of WebText · Common Crawl — a random slice of the web; very noisy, heavily filtered before use · C4 / RedPajama / SlimPajama — modern open mixtures; SlimPajama is cleaned and de-duplicated · FineWeb — filtered Common Crawl, 15 T tokens · FineWeb-Edu — educational subset, 1.3 T tokens, filtered by Llama-3-70B judgments · sample-10BT — the 10 B-token subset used for this run · `<|endoftext|>` (50256) — document delimiter, prepended to each document · uint16 shards — token storage format; 100 shards × 100 M tokens, shard 0 for validation · 19,073 steps — one epoch of 10 B tokens at 2\*\*19 tokens per step · 715 warmup steps — GPT-3's 375 M-token warmup at this batch size · sampling generator — a separate seeded `torch.Generator` so sampling does not disturb the training RNG · checkpoint — model `state_dict`; resuming also needs the optimizer state and RNG state · lm-evaluation-harness — Eleuther's evaluation infrastructure · HellaSwag — 4-way completion benchmark, ~10 K examples, adversarially generated wrong endings · smooth eval / early signal — improves gradually from chance, so small models show measurable progress · token-completion scoring — score each ending by average loss over its tokens and pick the lowest · option mask — marks which tokens belong to the ending and which are padding · 29.55 % — GPT-2 124M's HellaSwag score under this script; chance is 25 % · 33.24 % — the score after four epochs (~40 B tokens) · token efficiency — matching a published model on ~10× fewer tokens · contamination — benchmark data leaking into training, turning a validation curve into a training curve · epoch periodicity — the ripple caused by an unshuffled, fixed-order data loader · SFT — supervised fine-tuning; swap in conversational data to make a chat model · llm.c — pure C/CUDA implementation, identical losses, faster than the PyTorch reference

### 🎯 Quiz Hooks
- Q: What was GPT-2's training data, in one line? → A: WebText — outbound Reddit links with at least 3 karma, 45 M links and about 40 GB of text, never released.
- Q: What is OpenWebText? → A: a community attempt to reproduce GPT-2's unreleased WebText dataset.
- Q: Why is Common Crawl not used raw? → A: it is a random slice of the internet dominated by ad spam, stray tables and numbers, so it needs heavy filtering to be useful.
- Q: What is FineWeb-Edu and how was it filtered? → A: an educational subset of filtered Common Crawl — 1.3 T tokens — with Llama-3-70B automatically judging which content counts as educational.
- Q: How large is FineWeb, and which slice is used here? → A: 15 T tokens; the 10 B-token sample-10BT subset is used.
- Q: What token starts every pre-tokenized document, and what is its id? → A: `<|endoftext|>`, id 50256 — a document delimiter despite the name.
- Q: Why store tokens as `uint16`? → A: it holds values up to 65,535 and GPT-2's largest token id is 50256, so it fits in half the bytes of uint32.
- Q: How is the 10 B-token dataset laid out on disk? → A: 100 shards of exactly 100 M tokens, with shard 0 held back as the validation shard.
- Q: Why shard at all instead of one big file? → A: a single enormous file is awkward to work with on disk; equal shards are easy to load and iterate.
- Q: Where does 19,073 steps come from? → A: 10 B tokens ÷ 2\*\*19 tokens per step — one epoch.
- Q: Where does 715 warmup steps come from? → A: GPT-3's 375 M-token warmup divided by 2\*\*19 tokens per step.
- Q: With micro-batch 64 on 8 GPUs, what happens to gradient accumulation? → A: 64 × 1024 × 8 = 524,288 exactly equals the total batch, so no accumulation is needed.
- Q: Why keep a validation split when data is effectively infinite? → A: to compare against the released GPT-2 checkpoint on the same split, and because memorization becomes real as soon as you train for multiple epochs.
- Q: Why is beating GPT-2's loss on the FineWeb-Edu validation split not a fair win? → A: GPT-2 was trained on a very different distribution, so it is being tested off-distribution — a cross-check, not a verdict.
- Q: Why does sampling use its own `torch.Generator`? → A: so drawing samples does not disturb the global RNG state the training run depends on.
- Q: What did `torch.compile` break in this version? → A: generation and the HellaSwag eval, so it had to be disabled to get samples — trading speed for observability.
- Q: A model `state_dict` is not enough to resume training. What else is needed? → A: the optimizer state dict (Adam's `m` and `v`) and the RNG state.
- Q: What is HellaSwag, structurally? → A: a 4-way sentence-completion benchmark of ~10,000 examples drawn from ActivityNet and WikiHow.
- Q: How were HellaSwag's wrong answers produced? → A: generated by language models and filtered adversarially to be hard for models and easy for humans.
- Q: What were the human and model scores when HellaSwag was published, and now? → A: humans ~95 % against models at ~48 %; today models reach ~96 %, so it is effectively solved.
- Q: What does it mean that HellaSwag is a "smooth" eval with "early signal"? → A: accuracy rises gradually from the 25 % chance level, so even small, early models show measurable progress.
- Q: Why can't a 124M model be evaluated with A/B/C/D multiple choice? → A: models that small do not grasp associating a label with an option, so the task must be posed in its native form as token completion.
- Q: Describe the token-completion scoring procedure. → A: build four rows sharing the context, one per ending, padded with a mask over the option tokens; score each by average cross-entropy loss and pick the lowest.
- Q: Why is that format harder than the usual multiple choice? → A: the model never sees the competing options — each ending must win on its own probability.
- Q: What HellaSwag numbers matter here? → A: chance is 25 %, GPT-2 124M scores 29.55 % under this script, and GPT-2 XL reaches about 49 %.
- Q: How is the eval spread over 8 GPUs? → A: each rank takes examples where `i % world_size == rank`, and the counts are all-reduced with SUM before the master logs.
- Q: What did one epoch on 10 B tokens achieve? → A: validation loss below the released GPT-2 124M on the same split and HellaSwag above 29.55 % — with 10× fewer tokens than GPT-2's 100 B.
- Q: What did four epochs (~40 B tokens) achieve? → A: about 33.24 % on HellaSwag, approaching GPT-3 124M, which trained on 300 B tokens.
- Q: Give three candidate explanations for the ~10× token efficiency. → A: a narrower English-only distribution with little math or code; possible HellaSwag contamination in the training data; and better modern data quality per token through de-duplication and filtering.
- Q: Why would benchmark contamination be so damaging to the claim? → A: if the eval leaked into training, the curve you are reading is a training curve, not a measure of generalization.
- Q: What causes the once-per-epoch ripple in the loss curve? → A: an unshuffled dataset sample walked in fixed order, so the model re-sees the same document ordering every epoch.
- Q: What is the fix for the ripple? → A: permute documents within each shard and permute the shards themselves every epoch, breaking a spurious ordering correlation.
- Q: What does the run suggest about the inherited learning rate? → A: it is conservative — reports suggest the max LR can go roughly 3× higher and train faster.
- Q: How would you make the run faithful to GPT-3's sequence length? → A: set T = 2048 and halve the micro-batch to 32, keeping about 0.5 M tokens per step.
- Q: What can this model *not* do, and what would fix it? → A: it only dreams documents; supervised fine-tuning on a user/assistant conversational dataset turns it into a chat model.
- Q: What is llm.c, and what does the side-by-side comparison show? → A: a pure C/CUDA implementation of the same training; it prints identical losses and norms while running faster and starting sooner than the PyTorch reference.
