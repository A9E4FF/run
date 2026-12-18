
// includes

#include <cstdlib>
#include <fstream>
#include <iostream>
#include <map>
#include <string>

#include "common.hpp"
#include "libmy.hpp"
#include "var.hpp"

namespace var {

// variables

Variant_Type Variant;
int  Board_Size;
bool Book;
int  Book_Ply;
int  Book_Margin;
bool Ponder;
bool SMP;
int  Threads;
int  TT_Size;
bool BB;
int  BB_Size;

bool DXP_Server;
std::string DXP_Host;
int  DXP_Port;
bool DXP_Initiator;
int  DXP_Time;
int  DXP_Moves;
bool DXP_Board;
bool DXP_Search;

static std::map<std::string, std::string> Var;

// prototypes

static bool parse_board (const std::string & variant, int & files, int & ranks, int & parity);

static bool get_bool (const std::string & name);
static int  get_int  (const std::string & name);

// functions

void init() {

   set("variant", "frisian10");
   set("book", "true");
   set("book-ply", "4");
   set("book-margin", "4");
   set("ponder", "false");
   set("threads", "1");
   set("tt-size", "24");
   set("bb-size", "5");

   set("dxp-server", "true");
   set("dxp-host", "127.0.0.1");
   set("dxp-port", "27531");
   set("dxp-initiator", "false");
   set("dxp-time", "5");
   set("dxp-moves", "75");
   set("dxp-board", "false");
   set("dxp-search", "false");

   update();
}

void load(const std::string & file_name) {

   std::ifstream file(file_name);

   if (!file) {
      std::cerr << "unable to open file \"" << file_name << "\"" << std::endl;
      std::exit(EXIT_FAILURE);
   }

   while (true) {

      std::string name;
      file >> name;
      if (file.eof()) break;

      if (name == "#") { // comment

         std::string comment;
         std::getline(file, comment);

         if (file.eof()) {
            std::cerr << "invalid INI file" << std::endl;
            std::exit(EXIT_FAILURE);
         }

         file >> name;
         if (file.eof()) break;
      }

      std::string sep;
      file >> sep;
      if (file.eof() || sep != "=") {
         std::cerr << "invalid INI file" << std::endl;
         std::exit(EXIT_FAILURE);
      }

      std::string value;
      file >> value;
      if (file.eof()) {
         std::cerr << "invalid INI file" << std::endl;
         std::exit(EXIT_FAILURE);
      }

      set(name, value);
   }

   update();
}

void update() {

   std::string variant = get("variant");

   // frisianN (N x N), frisianXxY (X files, Y ranks; 5..12 each), optionally followed by "o" or "e":
   // the squares with (rank + file) odd (default) or even are dark, ranks and files counted from the top-left corner
   // (on odd boards both colourings are legal boards); maleys10 is the 10 x 10 Maleys board
   int files = 0, ranks = 0, parity = 1;
   if (variant == "maleys10") {
      Variant = Maleys; files = ranks = 10;
   } else if (!parse_board(variant, files, ranks, parity)) {
      std::cerr << "error: variant = \"" << variant << "\": this engine plays frisianN, frisianXxY (X, Y = 5..12, optional suffix o or e) and maleys10" << std::endl;
      std::exit(EXIT_FAILURE);
   } else {
      Variant = Frisian;
   }

   layout_init(files, ranks, parity);
   Board_Size = (files == ranks && parity == 1) ? files : 0; // the square classic boards have networks and a book

   Book        = get_bool("book");
   Book_Ply    = get_int("book-ply");
   Book_Margin = get_int("book-margin");
   Ponder      = get_bool("ponder");
   Threads     = get_int("threads");
   SMP         = Threads > 1;
   TT_Size     = 1 << get_int("tt-size");
   BB_Size     = get_int("bb-size");
   BB          = BB_Size > 0;

   DXP_Server    = get_bool("dxp-server");
   DXP_Host      = get("dxp-host");
   DXP_Port      = get_int("dxp-port");
   DXP_Initiator = get_bool("dxp-initiator");
   DXP_Time      = get_int("dxp-time");
   DXP_Moves     = get_int("dxp-moves");
   DXP_Board     = get_bool("dxp-board");
   DXP_Search    = get_bool("dxp-search");
}

std::string get(const std::string & name) {

   if (Var.find(name) == Var.end()) {
      std::cerr << "unknown variable: \"" << name << "\"" << std::endl;
      std::exit(EXIT_FAILURE);
   }

   return Var[name];
}

void set(const std::string & name, const std::string & value) {
   Var[name] = value;
}

static bool parse_board(const std::string & variant, int & files, int & ranks, int & parity) {

   const std::string prefix = "frisian";
   if (variant.compare(0, prefix.size(), prefix) != 0) return false;

   std::string s = variant.substr(prefix.size());
   parity = 1;
   if (!s.empty() && (s.back() == 'o' || s.back() == 'e')) {
      parity = (s.back() == 'o') ? 1 : 0;
      s.pop_back();
   }

   size_t x = s.find('x');
   std::string f = s.substr(0, x);
   std::string r = (x == std::string::npos) ? f : s.substr(x + 1);
   if (f.empty() || r.empty() || f.size() > 2 || r.size() > 2) return false;
   for (char c : f + r) if (c < '0' || c > '9') return false;

   files = std::stoi(f);
   ranks = std::stoi(r);
   return files >= 5 && files <= Max_Board && ranks >= 5 && ranks <= Max_Board;
}

static bool get_bool(const std::string & name) {

   std::string value = get(name);

   if (value == "true") {
      return true;
   } else if (value == "false") {
      return false;
   } else {
      std::cerr << "not a boolean: variable " << name << " = \"" << value << "\"" << std::endl;
      std::exit(EXIT_FAILURE);
      return false;
   }
}

static int get_int(const std::string & name) {
   return std::stoi(get(name));
}

std::string variant_name() {

   switch (Variant) {
      case Frisian : if (Board_Size != 0) return "_frisian" + std::to_string(Board_Size); // classic N x N (file names of the data)
                     return "_frisian" + std::to_string(File_Size) + "x" + std::to_string(Rank_Size) + (Dark_Parity ? "o" : "e");
      case Maleys :  return "_maleys" + std::to_string(File_Size);
      default :      return "";
   }
}

} // namespace var

