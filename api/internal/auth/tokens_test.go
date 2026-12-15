package auth

import "testing"

func TestRegisterAndAuthorize(t *testing.T) {
	reg := NewRegistry()

	dev, err := reg.RegisterDevice("cam-1", "Main Road")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if dev.CameraID != "cam-1" {
		t.Fatalf("expected camera_id cam-1, got %q", dev.CameraID)
	}
	if dev.Token == "" {
		t.Fatal("expected non-empty token")
	}

	camID, ok := reg.Authorize("Bearer " + dev.Token)
	if !ok || camID != "cam-1" {
		t.Fatalf("expected authorized cam-1, got camID=%q ok=%v", camID, ok)
	}

	if _, ok := reg.Authorize("Bearer invalid-token"); ok {
		t.Fatal("expected invalid token to be rejected")
	}
}
