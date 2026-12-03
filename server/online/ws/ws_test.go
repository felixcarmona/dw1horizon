package ws

import (
	"context"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/coder/websocket"

	"dw1horizon/online/hub"
	"dw1horizon/online/proto"
)

func dial(t *testing.T, url string) *websocket.Conn {
	c, _, err := websocket.Dial(context.Background(), "ws"+strings.TrimPrefix(url, "http"), nil)
	if err != nil {
		t.Fatal(err)
	}
	return c
}

func send(t *testing.T, c *websocket.Conn, typ uint8, req uint16, w *proto.Writer) {
	if err := c.Write(context.Background(), websocket.MessageBinary, proto.Frame{Type: typ, Req: req, Body: w.B}.Encode()); err != nil {
		t.Fatal(err)
	}
}

func recv(t *testing.T, c *websocket.Conn) proto.Frame {
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()
	_, b, err := c.Read(ctx)
	if err != nil {
		t.Fatal(err)
	}
	f, err := proto.Decode(b)
	if err != nil {
		t.Fatal(err)
	}
	return f
}

func hello(t *testing.T, c *websocket.Conn, ver string, k byte) proto.Frame {
	key := make([]byte, 16)
	key[0] = k
	send(t, c, proto.THello, 1, (&proto.Writer{}).Str(ver).Bytes(key))
	return recv(t, c)
}

func TestTwoPlayersMeet(t *testing.T) {
	srv := httptest.NewServer(Handler(hub.New(hub.Config{MinVersion: "0.0.11"})))
	defer srv.Close()
	a, b := dial(t, srv.URL), dial(t, srv.URL)
	if f := hello(t, a, "0.0.12", 1); f.Type != proto.TWelcome {
		t.Fatal(f)
	}
	hello(t, b, "0.0.12", 2)
	send(t, a, proto.TCreateRoom, 5, &proto.Writer{})
	code := (&proto.Reader{B: recv(t, a).Body}).Str()
	recv(t, a) // its own room state
	send(t, b, proto.TJoinRoom, 6, (&proto.Writer{}).Str(code))
	if f := recv(t, b); f.Type != proto.TRoomState || f.Req != 6 {
		t.Fatal(f)
	}
	if f := recv(t, a); f.Type != proto.TRoomState || f.Req != 0 || (&proto.Reader{B: f.Body}).Str() != code {
		t.Fatal("a must see b arrive", f)
	}
	b.Close(websocket.StatusNormalClosure, "") // disconnect leaves the room
	f := recv(t, a)
	r := &proto.Reader{B: f.Body}
	r.Str()
	if r.U8() != 1 {
		t.Fatal("a must see b go")
	}
}

func TestOldClientRejected(t *testing.T) {
	srv := httptest.NewServer(Handler(hub.New(hub.Config{MinVersion: "0.0.11"})))
	defer srv.Close()
	c := dial(t, srv.URL)
	if f := hello(t, c, "0.0.3", 1); f.Type != proto.TReject || f.Body[0] != proto.RejectVersion {
		t.Fatal(f)
	}
}
