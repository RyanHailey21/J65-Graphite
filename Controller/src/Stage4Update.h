#pragma once
#include <esp_ota_ops.h>
#include <esp_random.h>
#include <mbedtls/pk.h>
#include <mbedtls/sha256.h>
#include <atomic>

// Only the privately staged bench build supplies a public verification key.
// The dashboard task owns the transfer. The motor task alone grants the park.
namespace stage4 {
struct FirmwareUpdate {
  enum State { idle, requested, parked };
  std::atomic<State> state{idle};
  bool blocked() const { return state.load()!=idle; }
  bool park(bool allowed) {
    State expected=requested;
    state.compare_exchange_strong(expected,allowed ? parked : idle);
    return state.load()==parked;
  }
#ifdef J65_BENCH_OTA
  const esp_partition_t *running=nullptr, *target=nullptr;
  uint8_t identity[32]={}, nonce[16]={};
  uint32_t issued=0;
  bool valid=false;
  void begin() {
    running=esp_ota_get_running_partition();
    target=esp_ota_get_next_update_partition(nullptr);
    if (!running || target==running || esp_partition_get_sha256(running,identity)!=ESP_OK)
      target=nullptr;
  }
  static void hex(char *out,const uint8_t *bytes,size_t len) {
    for (size_t i=0;i<len;++i) snprintf(out+2*i,3,"%02x",bytes[i]);
  }
  esp_err_t info(httpd_req_t *req,bool stopped) {
    if (!target || !stopped) return conflict(req);
    esp_fill_random(nonce,sizeof nonce);
    issued=millis();
    valid=true;
    char hash[65],challenge[33],data[240];
    hex(hash,identity,sizeof identity);
    hex(challenge,nonce,sizeof nonce);
    snprintf(data,sizeof data,
      "{\"digest\":\"%s\",\"nonce\":\"%s\",\"address\":%u,\"next\":%u,\"size\":%u}",
      hash,challenge,unsigned(running->address),unsigned(target->address),unsigned(target->size));
    httpd_resp_set_hdr(req,"Cache-Control","no-store");
    httpd_resp_set_type(req,"application/json");
    return httpd_resp_sendstr(req,data);
  }
  static esp_err_t conflict(httpd_req_t *req) {
    httpd_resp_set_status(req,"409 Conflict");
    httpd_resp_sendstr(req,"Update requires stopped M0 and an inactive app slot");
    return ESP_FAIL;
  }
  bool verify(const uint8_t *packet) {
    // Fixed prefix: ESP image digest, one-byte DER length, padded P-256 signature.
    if (!valid || millis()-issued>30000 || !packet[32] || packet[32]>72) return false;
    valid=false;
    uint8_t message[48], hash[32];
    memcpy(message,nonce,16);
    memcpy(message+16,packet,32);
    mbedtls_pk_context key;
    mbedtls_pk_init(&key);
    const bool ok=!mbedtls_sha256(message,sizeof message,hash,0) &&
      !mbedtls_pk_parse_public_key(&key,OTA_PUBLIC_KEY,sizeof OTA_PUBLIC_KEY) &&
      !mbedtls_pk_verify(&key,MBEDTLS_MD_SHA256,hash,sizeof hash,packet+33,packet[32]);
    mbedtls_pk_free(&key);
    return ok;
  }
  static int receiveChunk(httpd_req_t *req,char *buf,size_t len,uint32_t start,uint32_t budget) {
    while (millis()-start<budget) {
      const int n=httpd_req_recv(req,buf,len);
      if (n!=HTTPD_SOCK_ERR_TIMEOUT) return millis()-start<budget ? n : -1;
    }
    return -1;
  }
  bool write(httpd_req_t *req,size_t length,const uint8_t *expected) {
    esp_ota_handle_t handle;
    if (esp_ota_begin(target,length,&handle)!=ESP_OK) return false;
    static char chunk[4096];
    const uint32_t start=millis();
    while (length) {
      const int n=receiveChunk(req,chunk,length<sizeof chunk ? length : sizeof chunk,start,90000);
      if (n<=0 || esp_ota_write(handle,chunk,n)!=ESP_OK) {
        esp_ota_abort(handle);
        return false;
      }
      length-=n;
    }
    uint8_t actual[32];
    return esp_ota_end(handle)==ESP_OK && esp_partition_get_sha256(target,actual)==ESP_OK &&
      !memcmp(actual,expected,sizeof actual) && esp_ota_set_boot_partition(target)==ESP_OK;
  }
  bool requestPark(bool allowParked) {
    State expected=idle;
    if (!state.compare_exchange_strong(expected,requested))
      return allowParked && expected==parked;
    for (int i=0;i<100 && state.load()==requested;++i) delay(5);
    expected=requested;
    state.compare_exchange_strong(expected,idle);
    return state.load()==parked;
  }
  esp_err_t receive(httpd_req_t *req,bool stopped) {
    uint8_t packet[105];
    if (!target || !stopped || req->content_len<=sizeof packet ||
        req->content_len-sizeof packet>target->size) return conflict(req);
    const uint32_t start=millis();
    for (size_t pos=0;pos<sizeof packet;) {
      const int n=receiveChunk(req,reinterpret_cast<char *>(packet)+pos,sizeof packet-pos,start,5000);
      if (n<=0) return ESP_FAIL;
      pos+=n;
    }
    if (!verify(packet)) {
      httpd_resp_send_err(req,HTTPD_403_FORBIDDEN,"Invalid or expired signature");
      return ESP_FAIL;
    }
    if (!requestPark(true)) return conflict(req);
    if (!write(req,req->content_len-sizeof packet,packet)) {
      httpd_resp_send_err(req,HTTPD_500_INTERNAL_SERVER_ERROR,"Update failed. M0 remains parked");
      return ESP_FAIL;
    }
    httpd_resp_sendstr(req,"Restarting");
    delay(200);
    ESP.restart();
    return ESP_OK;
  }
#endif
};
}
