// RunSparring: serves the embedded sparring page on localhost, opens it in the default browser and exits
// when the browser tab has been closed (the page pings every 5 seconds).
package main

import (
	_ "embed"
	"fmt"
	"net"
	"net/http"
	"os"
	"os/exec"
	"runtime"
	"sync/atomic"
	"time"
)

//go:embed sparring.html
var page []byte

func open(url string) {
	switch runtime.GOOS {
	case "windows":
		exec.Command("rundll32", "url.dll,FileProtocolHandler", url).Start()
	case "darwin":
		exec.Command("open", url).Start()
	default:
		exec.Command("xdg-open", url).Start()
	}
}

func main() {
	port := os.Getenv("RUNSPAR_PORT")
	if port == "" {
		port = "0"
	}
	var last atomic.Int64
	last.Store(time.Now().UnixNano())
	mux := http.NewServeMux()
	mux.HandleFunc("/ping", func(w http.ResponseWriter, r *http.Request) { last.Store(time.Now().UnixNano()); w.WriteHeader(204) })
	mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/" { http.NotFound(w, r); return }
		last.Store(time.Now().UnixNano())
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		w.Write(page)
	})
	ln, err := net.Listen("tcp", "127.0.0.1:"+port)
	if err != nil { fmt.Println(err); return }
	url := fmt.Sprintf("http://%s/", ln.Addr().String())
	go http.Serve(ln, mux)
	open(url)
	for {
		time.Sleep(2 * time.Second)
		if time.Since(time.Unix(0, last.Load())) > 25*time.Second { return }
	}
}
