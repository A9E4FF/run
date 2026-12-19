// Exact solver (retrograde analysis) for 2 kings against 1 king, and 1 king against 1 king, on any X x Y board with
// 4 <= X, Y <= 18.  Independent of the engine's bitboards (which stop at 72 squares): plain arrays.
//
//   kings_big X Y PARITY OUTDIR       PARITY 1: (rank + file) odd squares are dark (classic), 0: even
//
// Rules (as the engine's, see kings_solve.cpp): kings move along the diagonals, flying; they capture in all eight
// directions (diagonals, and rows and columns over the next dark square), flying; captured pieces stay on the board until
// the move is over and cannot be jumped twice; a capture is compulsory and the largest one must be played; no men, so no
// king restriction; no move limit and no repetition rule; a side that cannot move has lost.
// The side with 2 kings is White.  Writes OUTDIR/T_XxYo.bin (table) and OUTDIR/s_XxYo.json (statistics and lists).
//
// Table layout (int8): 2 v 1: ((b*(b-1)/2 + a) * S + k) * 2 + stm, a < b the white king squares, k the black king,
// stm 0 = White to move; then 1 v 1: N2 + (w * S + k) * 2 + stm.  Value from the side to move: +d win in d plies,
// -d loss in d plies, -127 no move (lost in 0 plies), 0 draw.  Squares are numbered row by row from the top, from 0.

#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

typedef uint32_t u32;
static const u32 TERM = 0xFFFFFFFFu; // the side that has to move has no pieces left: it has lost

static int X, Y, PAR, S;
static std::vector<std::array<int, 8>> nb;
static std::vector<int> rowOf, colOf;
static int idxOf[20][20];
static const int DR[8] = {-1, -1, 1, 1, -2, 2, 0, 0}, DC[8] = {-1, 1, -1, 1, 0, 0, -2, 2};
static u32 N2; // size of the 2 v 1 part

static inline u32 id2(int a, int b, int k, int stm) { if (a > b) std::swap(a, b); return u32(((b * (b - 1) / 2 + a) * (long long)S + k) * 2 + stm); }
static inline u32 id1(int w, int k, int stm) { return N2 + u32((w * (long long)S + k) * 2 + stm); }

static std::vector<signed char> occ; // 0 empty, 1 white, 2 black

struct Cap { int at, taken, ncap, piece; };

static int g_mc, g_ec, g_ne, g_enemy[2], g_piece;
static std::vector<Cap> g_caps;

static void rec(int at, int taken, int ncap) {
   bool ext = false;
   for (int d = 0; d < 8; d++) {
      int s = nb[at][d];
      while (s >= 0 && occ[s] == 0) s = nb[s][d];
      if (s < 0 || occ[s] != g_ec) continue;
      int j = (g_enemy[0] == s) ? 0 : 1;
      if ((taken >> j) & 1) continue;
      int l = nb[s][d];
      while (l >= 0 && occ[l] == 0) { ext = true; rec(l, taken | (1 << j), ncap + 1); l = nb[l][d]; }
   }
   if (!ext && taken) g_caps.push_back({at, taken, ncap, g_piece});
}

// successors of a position (stm to move; whites w[0..nw), black king k) as ids, TERM = the opponent has no pieces
static void gen(int stm, const int * w, int nw, int k, std::vector<u32> & out) {
   out.clear();
   for (int i = 0; i < nw; i++) occ[w[i]] = 1;
   occ[k] = 2;
   int mine[2], nm, mc;
   if (stm == 0) { nm = nw; mine[0] = w[0]; mine[1] = nw > 1 ? w[1] : -1; mc = 1; g_ec = 2; g_ne = 1; g_enemy[0] = k; g_enemy[1] = -1; }
   else { nm = 1; mine[0] = k; mine[1] = -1; mc = 2; g_ec = 1; g_ne = nw; g_enemy[0] = w[0]; g_enemy[1] = nw > 1 ? w[1] : -1; }
   g_mc = mc;
   g_caps.clear();
   for (int i = 0; i < nm; i++) {
      int f = mine[i];
      occ[f] = 0; // lift the moving king
      g_piece = i;
      rec(f, 0, 0);
      occ[f] = mc;
   }
   if (!g_caps.empty()) {
      int mx = 0;
      for (auto & c : g_caps) mx = std::max(mx, c.ncap);
      for (auto & c : g_caps) {
         if (c.ncap != mx) continue;
         if (stm == 0) { out.push_back(TERM); continue; } // White took the black king
         int rem[2], nr = 0;
         for (int j = 0; j < nw; j++) if (!((c.taken >> j) & 1)) rem[nr++] = w[j];
         if (nr == 0) out.push_back(TERM);
         else out.push_back(nr == 2 ? id2(rem[0], rem[1], c.at, 0) : id1(rem[0], c.at, 0));
      }
   } else {
      for (int i = 0; i < nm; i++) {
         int f = mine[i];
         for (int d = 0; d < 4; d++) {
            for (int s = nb[f][d]; s >= 0 && occ[s] == 0; s = nb[s][d]) {
               if (stm == 0) {
                  int nw2[2] = {w[0], nw > 1 ? w[1] : -1};
                  nw2[i] = s;
                  out.push_back(nw == 2 ? id2(nw2[0], nw2[1], k, 1) : id1(nw2[0], k, 1));
               } else {
                  out.push_back(nw == 2 ? id2(w[0], w[1], s, 0) : id1(w[0], s, 0));
               }
            }
         }
      }
   }
   std::sort(out.begin(), out.end());
   out.erase(std::unique(out.begin(), out.end()), out.end());
   for (int i = 0; i < nw; i++) occ[w[i]] = 0;
   occ[k] = 0;
}

static bool hasCap(int side, const int * w, int nw, int k) { // side 0 White, 1 Black; occ must be set
   int mc = side == 0 ? 1 : 2, ec = 3 - mc;
   int ps[2], np;
   if (side == 0) { np = nw; ps[0] = w[0]; ps[1] = nw > 1 ? w[1] : -1; } else { np = 1; ps[0] = k; ps[1] = -1; }
   for (int i = 0; i < np; i++)
      for (int d = 0; d < 8; d++) {
         int s = nb[ps[i]][d];
         while (s >= 0 && occ[s] == 0) s = nb[s][d];
         if (s < 0 || occ[s] != ec) continue;
         int l = nb[s][d];
         if (l >= 0 && occ[l] == 0) return true;
      }
   (void)mc;
   return false;
}

int main(int argc, char * argv[]) {
   if (argc < 5) { std::fprintf(stderr, "usage: kings_big X Y PARITY OUTDIR\n"); return 1; }
   X = std::atoi(argv[1]); Y = std::atoi(argv[2]); PAR = std::atoi(argv[3]);
   std::string outdir = argv[4];
   if (X < 4 || Y < 4 || X > 18 || Y > 18) { std::fprintf(stderr, "board size must be 4..18\n"); return 1; }

   for (int r = 0; r < 20; r++) for (int c = 0; c < 20; c++) idxOf[r][c] = -1;
   S = 0;
   for (int r = 0; r < Y; r++) for (int c = 0; c < X; c++) if (((r + c) & 1) == PAR) { idxOf[r][c] = S++; rowOf.push_back(r); colOf.push_back(c); }
   nb.assign(S, std::array<int, 8>());
   for (int s = 0; s < S; s++) for (int d = 0; d < 8; d++) {
      int r = rowOf[s] + DR[d], c = colOf[s] + DC[d];
      nb[s][d] = (r < 0 || r >= Y || c < 0 || c >= X) ? -1 : idxOf[r][c];
   }
   occ.assign(S, 0);
   N2 = u32((long long)(S * (S - 1) / 2) * S * 2);
   u32 N = N2 + u32(S * S * 2);

   // valid positions
   auto valid = [&](u32 id, int & a, int & b, int & k, int & stm) -> bool {
      stm = id & 1;
      if (id < N2) {
         u32 q = id >> 1; k = q % S; u32 pi = q / S;
         b = 1; while ((b + 1) * b / 2 <= int(pi)) b++; // b(b-1)/2 <= pi < b(b+1)/2
         a = int(pi) - b * (b - 1) / 2;
         return k != a && k != b;
      }
      u32 q = (id - N2) >> 1; k = q % S; a = q / S; b = -1;
      return a != k;
   };

   // successor lists (counted first, then filled)
   std::vector<u32> cnt(N + 1, 0), tmp;
   std::vector<int8_t> ok(N, 0);
   for (u32 id = 0; id < N; id++) {
      int a, b, k, stm; if (!valid(id, a, b, k, stm)) continue;
      ok[id] = 1;
      int w[2] = {a, b};
      gen(stm, w, b >= 0 ? 2 : 1, k, tmp);
      cnt[id + 1] = u32(tmp.size());
   }
   for (u32 i = 0; i < N; i++) cnt[i + 1] += cnt[i];
   std::vector<u32> succ(cnt[N]);
   for (u32 id = 0; id < N; id++) {
      if (!ok[id]) continue;
      int a, b, k, stm; valid(id, a, b, k, stm);
      int w[2] = {a, b};
      gen(stm, w, b >= 0 ? 2 : 1, k, tmp);
      std::copy(tmp.begin(), tmp.end(), succ.begin() + cnt[id]);
   }
   std::fprintf(stderr, "%dx%d%c: %d squares, %u positions, %u moves\n", X, Y, PAR ? 'o' : 'e', S, N, cnt[N]);

   // retrograde analysis, round d fixes the wins and losses of depth d
   std::vector<signed char> res(N, 0);
   std::vector<uint8_t> depth(N, 0);
   std::vector<u32> open;
   for (u32 id = 0; id < N; id++) {
      if (!ok[id]) continue;
      if (cnt[id] == cnt[id + 1]) { res[id] = -1; depth[id] = 0; } // no move: lost in 0
      else open.push_back(id);
   }
   int empty = 0;
   for (int d = 1; d < 250; d++) {
      std::vector<u32> wins, losses;
      for (u32 id : open) {
         bool anyLoss = false, allWin = true; int maxWin = 0;
         for (u32 e = cnt[id]; e < cnt[id + 1]; e++) {
            u32 s = succ[e];
            if (s == TERM) { if (d == 1) anyLoss = true; allWin = false; continue; }
            if (res[s] == -1) { if (depth[s] == d - 1) { anyLoss = true; break; } allWin = false; }
            else if (res[s] == 1) maxWin = std::max<int>(maxWin, depth[s]);
            else allWin = false;
         }
         if (anyLoss) wins.push_back(id);
         else if (allWin && maxWin == d - 1) losses.push_back(id);
      }
      if (d > 126 && (!wins.empty() || !losses.empty())) { std::fprintf(stderr, "depth above 126\n"); return 2; }
      for (u32 id : wins) { res[id] = 1; depth[id] = uint8_t(d); }
      for (u32 id : losses) { res[id] = -1; depth[id] = uint8_t(d); }
      if (wins.empty() && losses.empty()) { if (++empty == 2) break; } else empty = 0;
      std::vector<u32> rest; rest.reserve(open.size());
      for (u32 id : open) if (res[id] == 0) rest.push_back(id);
      open.swap(rest);
   }

   // table
   std::vector<int8_t> table(N, 0);
   for (u32 id = 0; id < N; id++) {
      if (!ok[id]) continue;
      if (res[id] == 1) table[id] = int8_t(depth[id]);
      else if (res[id] == -1) table[id] = depth[id] == 0 ? int8_t(-127) : int8_t(-int(depth[id]));
   }
   std::string tag = std::to_string(X) + "x" + std::to_string(Y) + (PAR ? "o" : "e");
   FILE * ft = std::fopen((outdir + "/T_" + tag + ".bin").c_str(), "wb");
   std::fwrite(table.data(), 1, table.size(), ft);
   std::fclose(ft);

   // symmetries that keep the dark squares dark
   std::vector<std::vector<int>> syms;
   {
      std::vector<std::pair<int, int>> dummy;
      for (int op = 0; op < 8; op++) {
         if (op >= 4 && X != Y) break;
         std::vector<int> m(S); bool good = true;
         for (int s = 0; s < S && good; s++) {
            int r = rowOf[s], c = colOf[s], r2, c2;
            switch (op) {
               case 0: r2 = r; c2 = c; break;
               case 1: r2 = r; c2 = X - 1 - c; break;
               case 2: r2 = Y - 1 - r; c2 = c; break;
               case 3: r2 = Y - 1 - r; c2 = X - 1 - c; break;
               case 4: r2 = c; c2 = r; break;
               case 5: r2 = c; c2 = Y - 1 - r; break;
               case 6: r2 = X - 1 - c; c2 = r; break;
               default: r2 = X - 1 - c; c2 = Y - 1 - r; break;
            }
            if (r2 < 0 || r2 >= Y || c2 < 0 || c2 >= X || idxOf[r2][c2] < 0) good = false; else m[s] = idxOf[r2][c2];
         }
         if (good) syms.push_back(m);
      }
   }
   auto canonical = [&](int a, int b, int k) {
      for (auto & m : syms) {
         int a2 = m[a], b2 = m[b], k2 = m[k];
         if (a2 > b2) std::swap(a2, b2);
         if (a2 != a ? a2 < a : (b2 != b ? b2 < b : k2 < k)) return false;
      }
      return true;
   };

   // statistics: per side to move and quiet / all
   struct Row { long long n = 0, won = 0, drawn = 0, lost = 0; int longest = 0; long long in7 = 0; };
   Row rows[2][2];
   std::vector<std::vector<long long>> hist(2); // quiet positions won by the 2 kings, by White moves
   struct Heat { long long n = 0, won = 0, in7 = 0; int longest = 0, ba = -1, bb = -1; };
   std::vector<Heat> heat[2];
   std::vector<long long> drawCount[2];
   std::vector<std::vector<std::array<int, 3>>> drawReps[2];
   for (int s = 0; s < 2; s++) { heat[s].assign(S, Heat()); drawCount[s].assign(S, 0); drawReps[s].assign(S, {}); }
   std::vector<int> wmCount(300, 0), wmCountB(300, 0);
   struct Lw { int wm, a, b, k, stm; };
   std::vector<Lw> longs[2];
   int maxWm[2] = {0, 0};
   std::vector<long long> histCnt[2];
   histCnt[0].assign(130, 0); histCnt[1].assign(130, 0);
   for (int pass = 0; pass < 2; pass++) {
      int thr[2] = {0, 0};
      if (pass == 1) for (int s = 0; s < 2; s++) { // threshold giving at least 60 classes (counted in pass 0)
         int acc = 0, t = maxWm[s];
         std::vector<int> & wc = s == 0 ? wmCount : wmCountB;
         while (t > 0 && acc + wc[t] < 60) { acc += wc[t]; t--; }
         thr[s] = t;
      }
      for (u32 id = 0; id < N2; id++) {
         if (!ok[id]) continue;
         int a, b, k, stm; valid(id, a, b, k, stm);
         int w[2] = {a, b};
         occ[a] = 1; occ[b] = 1; occ[k] = 2;
         bool quiet = !hasCap(0, w, 2, k) && !hasCap(1, w, 2, k);
         occ[a] = 0; occ[b] = 0; occ[k] = 0;
         bool twoWins = stm == 0 ? res[id] == 1 : res[id] == -1;
         bool loneWins = stm == 0 ? res[id] == -1 : res[id] == 1;
         int wm = -1;
         if (twoWins) wm = stm == 0 ? (depth[id] + 1) / 2 : depth[id] / 2;
         if (pass == 0) {
            for (int q = 0; q < 2; q++) {
               if (q == 1 && !quiet) continue;
               Row & r = rows[stm][q];
               r.n++;
               if (twoWins) { r.won++; r.longest = std::max(r.longest, wm); if (wm <= 7) r.in7++; }
               else if (loneWins) r.lost++; else r.drawn++;
            }
            if (quiet) {
               Heat & h = heat[stm][k];
               h.n++;
               if (twoWins) {
                  h.won++; if (wm <= 7) h.in7++;
                  if (wm >= h.longest) { h.longest = wm; h.ba = a; h.bb = b; }
                  if (wm < 130) histCnt[stm][wm]++;
               } else if (!loneWins) {
                  drawCount[stm][k]++;
                  if (drawReps[stm][k].size() < 8 && canonical(a, b, k)) drawReps[stm][k].push_back({a, b, k});
               }
               if (twoWins && canonical(a, b, k)) {
                  if (wm < 300) (stm == 0 ? wmCount : wmCountB)[wm]++;
                  maxWm[stm] = std::max(maxWm[stm], wm);
               }
            }
         } else if (quiet && twoWins && wm >= thr[stm] && canonical(a, b, k)) {
            longs[stm].push_back({wm, a, b, k, stm});
         }
      }
   }
   for (int s = 0; s < 2; s++) {
      std::stable_sort(longs[s].begin(), longs[s].end(), [](const Lw & x, const Lw & y) { return x.wm > y.wm; });
      if (longs[s].size() > 60) longs[s].resize(60);
   }

   FILE * f = std::fopen((outdir + "/s_" + tag + ".json").c_str(), "w");
   std::fprintf(f, "{\"board\":\"%s\",\"files\":%d,\"ranks\":%d,\"squares\":%d,\"symmetries\":%d,\"rows\":[", tag.c_str(), X, Y, S, int(syms.size()));
   bool first = true;
   for (int stm = 0; stm < 2; stm++) for (int q = 0; q < 2; q++) {
      Row & r = rows[stm][q];
      std::fprintf(f, "%s{\"stm\":\"%s\",\"quiet\":%s,\"n\":%lld,\"won\":%lld,\"drawn\":%lld,\"lost\":%lld,\"longest\":%d,\"in7\":%lld}", first ? "" : ",", stm == 0 ? "W" : "B", q ? "true" : "false", r.n, r.won, r.drawn, r.lost, r.longest, r.in7);
      first = false;
   }
   std::fprintf(f, "],\"hist\":[");
   for (int s = 0; s < 2; s++) {
      int mx = 0; for (int i = 0; i < 130; i++) if (histCnt[s][i]) mx = i;
      std::fprintf(f, "%s[", s ? "," : "");
      for (int i = 0; i <= mx; i++) std::fprintf(f, "%s%lld", i ? "," : "", histCnt[s][i]);
      std::fprintf(f, "]");
   }
   std::fprintf(f, "],\"heat\":[");
   for (int s = 0; s < 2; s++) {
      std::fprintf(f, "%s[", s ? "," : "");
      for (int k = 0; k < S; k++) { Heat & h = heat[s][k]; std::fprintf(f, "%s[%lld,%lld,%lld,%d,%d,%d]", k ? "," : "", h.n, h.won, h.in7, h.longest, h.ba, h.bb); }
      std::fprintf(f, "]");
   }
   std::fprintf(f, "],\"drawCount\":[");
   for (int s = 0; s < 2; s++) {
      std::fprintf(f, "%s[", s ? "," : "");
      for (int k = 0; k < S; k++) std::fprintf(f, "%s%lld", k ? "," : "", drawCount[s][k]);
      std::fprintf(f, "]");
   }
   std::fprintf(f, "],\"drawReps\":[");
   for (int s = 0; s < 2; s++) {
      std::fprintf(f, "%s[", s ? "," : "");
      bool fi = true;
      for (int k = 0; k < S; k++) for (auto & p : drawReps[s][k]) { std::fprintf(f, "%s[%d,%d,%d]", fi ? "" : ",", p[0], p[1], p[2]); fi = false; }
      std::fprintf(f, "]");
   }
   std::fprintf(f, "],\"longs\":[");
   for (int s = 0; s < 2; s++) {
      std::fprintf(f, "%s[", s ? "," : "");
      for (size_t i = 0; i < longs[s].size(); i++) { Lw & l = longs[s][i]; std::fprintf(f, "%s[%d,%d,%d,%d]", i ? "," : "", l.wm, l.a, l.b, l.k); }
      std::fprintf(f, "]");
   }
   std::fprintf(f, "]}\n");
   std::fclose(f);
   return 0;
}
