// Command online-server runs the online battles server.
//
//	online-server -addr :8300 -min-version 0.0.12            (production)
//	online-server -addr :8301 -allow-dev                      (staging)
package main

import (
	"flag"
	"log"
	"net/http"

	"dw1horizon/online/hub"
	"dw1horizon/online/ws"
)

func main() {
	addr := flag.String("addr", ":8300", "listen address (put TLS in front, or use -cert and -key)")
	minV := flag.String("min-version", "", "oldest client version accepted (empty: any)")
	dev := flag.Bool("allow-dev", false, "accept development builds (staging instance)")
	cert := flag.String("cert", "", "TLS certificate")
	key := flag.String("key", "", "TLS key")
	flag.Parse()
	mux := http.NewServeMux()
	mux.Handle("/ws", ws.Handler(hub.New(hub.Config{MinVersion: *minV, AllowDev: *dev})))
	log.Println("listening on", *addr)
	if *cert != "" {
		log.Fatal(http.ListenAndServeTLS(*addr, *cert, *key, mux))
	}
	log.Fatal(http.ListenAndServe(*addr, mux))
}
