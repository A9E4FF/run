// Exact solver (retrograde analysis) for 2 kings against 1 king, and 1 king against 1 king, on any X x Y board.
//
//   kings_solve VARIANT [csv-file [stats-json-file]]        VARIANT as for perft: frisian5x5o, frisian7x7e, ...
//
// Uses the engine's own move generator, so the rules are the engine's: kings move along the diagonals, capture
// in all eight directions (flying), a capture is compulsory and the largest one must be played; there are no men,
// so the king restriction does not apply.  No move limit and no repetition rule: a position that cannot be
// forced to a win is a draw.  A side that cannot move (or has no pieces) has lost.
// Values are from the side to move: +d win in d plies, -d loss in d plies, 0 draw.
//
// build: see Makefile; run from the engine folder.

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <string>
#include <tuple>
#include <vector>
#include "bit.hpp"
#include "common.hpp"
#include "gen.hpp"
#include "hash.hpp"
#include "libmy.hpp"
#include "list.hpp"
#include "move.hpp"
#include "pos.hpp"
#include "var.hpp"

typedef std::tuple<uint64_t, uint64_t, uint64_t, uint64_t, int> PKey; // wk lo/hi, bk lo/hi, side to move

static PKey key_of(const Pos & p) {
   u128 w = u128(p.wk()), b = u128(p.bk());
   return PKey(uint64_t(w), uint64_t(w >> 64), uint64_t(b), uint64_t(b >> 64), p.turn() == White ? 0 : 1);
}

struct Rec {
   Pos pos;
   std::vector<int> succ; // indices; -1 = the side that moved captured everything (we lose: terminal loss for the new mover)
   int pieces[2];
};

int main(int argc, char * argv[]) {

   if (argc < 2) { std::fprintf(stderr, "usage: kings_solve VARIANT [csv]\n"); return 1; }

   var::init();
   var::set("variant", argv[1]);
   var::update();
   bit::init();
   hash::init();
   pos::init();
   ml::rand_init();

   std::vector<Square> sqs;
   for (Square sq : bit::Squares) sqs.push_back(sq);
   int n = int(sqs.size());

   std::vector<Rec> nodes;
   std::map<PKey, int> index;

   auto add = [&](const Pos & p) -> int {
      PKey k = key_of(p);
      auto it = index.find(k);
      if (it != index.end()) return it->second;
      int id = int(nodes.size());
      index[k] = id;
      Rec nd;
      nd.pos = p;
      nodes.push_back(nd);
      return id;
   };

   // all placements: 2 white kings against 1 black king, and 1 against 1, both sides to move
   std::vector<int> two, one;
   for (int t = 0; t < 2; t++) {
      Side turn = t == 0 ? White : Black;
      for (int k = 0; k < n; k++) {
         for (int a = 0; a < n; a++) {
            if (a == k) continue;
            one.push_back(add(Pos(turn, Bit(0), Bit(0), bit::bit(sqs[a]), bit::bit(sqs[k]))));
            for (int b = a + 1; b < n; b++) {
               if (b == k) continue;
               two.push_back(add(Pos(turn, Bit(0), Bit(0), bit::bit(sqs[a]) | bit::bit(sqs[b]), bit::bit(sqs[k]))));
            }
         }
      }
   }

   // successors (every successor of a 2 v 1 or 1 v 1 position is again one of these, or a terminal)
   for (size_t i = 0; i < nodes.size(); i++) {
      Pos p = nodes[i].pos;
      List list;
      gen_moves(list, p);
      for (Move mv : list) {
         Pos q = p.succ(mv);
         // the new side to move has no pieces: terminal loss for it
         bool empty = (q.turn() == White) ? (q.wk() == 0) : (q.bk() == 0);
         int s = empty ? -1 : add(q);
         nodes[i].succ.push_back(s);
      }
   }
   std::fprintf(stderr, "%s: %zu positions\n", argv[1], nodes.size());

   // retrograde analysis in rounds: round d fixes the losses and wins of depth d
   // a position with no move is a loss in 0 plies
   std::vector<int> depth(nodes.size(), 0);
   std::vector<signed char> res(nodes.size(), 0); // 0 open, 1 win, -1 loss
   for (size_t i = 0; i < nodes.size(); i++) if (nodes[i].succ.empty()) { res[i] = -1; depth[i] = 0; }

   auto lossDepth = [&](int s) -> int { return s < 0 ? 0 : (res[s] == -1 ? depth[s] : -1); };

   int empty_rounds = 0;
   for (int d = 1; d < 1000; d++) {
      std::vector<int> newWins, newLosses;
      for (size_t i = 0; i < nodes.size(); i++) {
         if (res[i] != 0) continue;
         bool anyLossPrev = false, allWin = true;
         int maxWin = 0;
         for (int s : nodes[i].succ) {
            int ld = lossDepth(s);
            if (ld == d - 1) anyLossPrev = true;
            if (s < 0 || res[s] != 1) allWin = false; else maxWin = std::max(maxWin, depth[s]);
         }
         if (anyLossPrev) newWins.push_back(int(i));
         else if (allWin && maxWin == d - 1) newLosses.push_back(int(i));
      }
      // wins appear on odd depths and losses on even ones: two empty rounds in a row end the analysis
      if (newWins.empty() && newLosses.empty()) { if (++empty_rounds == 2) break; } else empty_rounds = 0;
      for (int i : newWins) { res[i] = 1; depth[i] = d; }
      for (int i : newLosses) { res[i] = -1; depth[i] = d; }
   }

   // summary
   auto stats = [&](const std::vector<int> & ids, const char * name) {
      for (int stm = 0; stm < 2; stm++) {
         int w = 0, dr = 0, l = 0, maxw = 0, maxl = 0, w13 = 0, tot = 0;
         int qw = 0, qd = 0, ql = 0, qtot = 0, qw13 = 0;
         for (int i : ids) {
            const Pos & p = nodes[i].pos;
            if ((p.turn() == White ? 0 : 1) != stm) continue;
            tot++;
            bool quiet = true;
            { List l1; gen_captures(l1, p); if (l1.size()) quiet = false; }
            { Pos o(side_opp(p.turn()), Bit(0), Bit(0), p.wk(), p.bk()); List l2; gen_captures(l2, o); if (l2.size()) quiet = false; }
            if (quiet) qtot++;
            if (res[i] == 1) { w++; maxw = std::max(maxw, depth[i]); if (depth[i] <= 13) w13++; if (quiet) { qw++; if (depth[i] <= 13) qw13++; } }
            else if (res[i] == -1) { l++; maxl = std::max(maxl, depth[i]); if (quiet) ql++; }
            else { dr++; if (quiet) qd++; }
         }
         std::printf("%s, %s to move: %d positions: %d won (longest %d plies), %d drawn, %d lost (longest %d plies); "
                     "won within 13 plies: %d\n", name, stm == 0 ? "White" : "Black", tot, w, maxw, dr, l, maxl, w13);
         std::printf("   quiet positions (no capture for either side): %d: %d won, %d drawn, %d lost; quiet and won within 13 plies: %d\n",
                     qtot, qw, qd, ql, qw13);
      }
   };
   std::printf("board %s: %d x %d, %d dark squares\n", argv[1], File_Size, Rank_Size, n);
   stats(two, "2 kings v 1 (the side with 2 kings is White)");
   stats(one, "1 king v 1");

   if (argc > 3) { // machine-readable statistics for the master table
      FILE * g = std::fopen(argv[3], "w");
      std::fprintf(g, "{\"board\":\"%s\",\"files\":%d,\"ranks\":%d,\"squares\":%d,\"rows\":[", argv[1], File_Size, Rank_Size, n);
      bool first = true;
      for (int stm = 0; stm < 2; stm++) {
         for (int quiet = 0; quiet < 2; quiet++) {
            // the side with 2 kings is White; "won" = the 2-king side wins, "lost" = the lone king wins
            int tot = 0, won = 0, drawn = 0, lost = 0, longest = 0, in7 = 0;
            for (int i : two) {
               const Pos & p = nodes[i].pos;
               if ((p.turn() == White ? 0 : 1) != stm) continue;
               bool q = true;
               { List l1; gen_captures(l1, p); if (l1.size()) q = false; }
               { Pos o(side_opp(p.turn()), Bit(0), Bit(0), p.wk(), p.bk()); List l2; gen_captures(l2, o); if (l2.size()) q = false; }
               if (quiet && !q) continue;
               tot++;
               bool twoWins = (stm == 0) ? res[i] == 1 : res[i] == -1;
               bool loneWins = (stm == 0) ? res[i] == -1 : res[i] == 1;
               if (twoWins) {
                  won++;
                  int wm = (stm == 0) ? (depth[i] + 1) / 2 : depth[i] / 2; // White moves until the capture
                  longest = std::max(longest, wm);
                  if (wm <= 7) in7++;
               } else if (loneWins) lost++;
               else drawn++;
            }
            std::fprintf(g, "%s{\"stm\":\"%s\",\"quiet\":%s,\"n\":%d,\"won\":%d,\"drawn\":%d,\"lost\":%d,\"longest\":%d,\"in7\":%d}",
                         first ? "" : ",", stm == 0 ? "W" : "B", quiet ? "true" : "false", tot, won, drawn, lost, longest, in7);
            first = false;
         }
      }
      std::fprintf(g, "]}\n");
      std::fclose(g);
   }
   if (argc > 2) {
      FILE * f = std::fopen(argv[2], "w");
      std::fprintf(f, "wk1,wk2,bk,side_to_move,value (side to move: +d win in d plies, -d loss, 0 draw; a position without a move is a loss in 0); wk2 = 0 means 1 king against 1; squares numbered row by row from 1\n");
      for (const std::vector<int> * ids : {&two, &one}) { // 1 v 1 rows have wk2 = 0
         for (int i : *ids) {
            const Pos & p = nodes[i].pos;
            std::vector<int> w;
            for (Square sq : p.wk()) w.push_back(square_to_std(sq));
            if (w.size() == 1) w.push_back(0);
            int k = 0;
            for (Square sq : p.bk()) k = square_to_std(sq);
            int v = res[i] == 1 ? depth[i] : (res[i] == -1 ? -depth[i] : 0);
            std::fprintf(f, "%d,%d,%d,%c,%d\n", w[0], w[1], k, p.turn() == White ? 'W' : 'B', v);
         }
      }
      std::fclose(f);
   }
   return 0;
}
