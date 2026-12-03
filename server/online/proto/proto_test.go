package proto

import "testing"

func TestRoundTrip(t *testing.T) {
	body := (&Writer{}).Str("1.2.3").Bytes([]byte{1, 2, 3}).U8(9).U16(0x1234).B
	b := Frame{Type: THello, Req: 513, Body: body}.Encode()
	f, err := Decode(b)
	if err != nil || f.Type != THello || f.Req != 513 {
		t.Fatal(f, err)
	}
	r := &Reader{B: f.Body}
	if r.Str() != "1.2.3" || len(r.Bytes()) != 3 || r.U8() != 9 || r.U16() != 0x1234 || r.Err != nil || len(r.B) != 0 {
		t.Fatal("fields")
	}
	r.U16()
	if r.Err == nil {
		t.Fatal("read past the end must fail")
	}
}

func TestBadFrames(t *testing.T) {
	if _, err := Decode([]byte{1, 2}); err == nil {
		t.Fatal("short")
	}
	if _, err := Decode([]byte{9, 1, 0, 0}); err == nil {
		t.Fatal("version")
	}
	r := &Reader{B: []byte{0, 5, 1}}
	r.Str()
	if r.Err == nil {
		t.Fatal("length past the end")
	}
}
