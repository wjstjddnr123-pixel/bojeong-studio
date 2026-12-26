(() => {
  let busy = false, timer;
  const notice = document.createElement('div');
  notice.setAttribute('role', 'status');
  notice.style.cssText = 'position:fixed;bottom:48px;left:50%;transform:translateX(-50%);background:#20282b;color:white;padding:10px 16px;border:1px solid #779590;border-radius:8px;z-index:9999;pointer-events:none';
  notice.hidden = true;
  document.body.append(notice);
  function message(text) {
    clearTimeout(timer);
    notice.textContent = text;
    notice.hidden = false;
    timer = setTimeout(() => {notice.hidden = true}, 3800);
  }
  window.finalPsdButton = getKey => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'openPsd';
    button.textContent = location.protocol==='file:'?'최종 PSD 파일':'최종 PSD 열기';
    button.title = location.protocol==='file:'?'최종 PSD 경로 확인':'Photoshop에서 이 사진의 최종 PSD를 엽니다';
    button.style.cssText = 'color:#acd8ff;border-color:#44627c;white-space:nowrap';
    button.onclick = async () => {
      if (busy) return;
      const key = getKey();
      if (!key) return message('먼저 사진을 선택해 주세요.');
      if(location.protocol==='file:'){
        const path=finalPaths[key];
        if(!path)return message('PSD 경로를 찾지 못했습니다.');
        return message('1219_비너스_2/'+path+'  |  직접 열려면 설정/검수시작.command 실행');
      }
      busy = button.disabled = true;
      message('Photoshop으로 여는 중…');
      try {
        const response = await fetch('/psd/open', {
          method: 'POST', headers: {'Content-Type':'application/json'},
          body: JSON.stringify({key,project:decodeURIComponent(location.pathname.split("/")[1])}), signal: AbortSignal.timeout(18000)
        });
        const result = await response.json();
        message(response.ok && result.ok ? 'Photoshop 열기 요청 완료 · '+result.name :
          result.error || '최종 PSD를 열 수 없습니다.');
      } catch {
        message('검수 서버 연결을 확인한 후 다시 시도해 주세요.');
      } finally {
        busy = button.disabled = false;
      }
    };
    return button;
  };
  const tool = document.getElementById('liquify');
  if (tool) {
    const brand = 'F';
    tool.before(window.finalPsdButton(() => row && brand + row.n));
  }
})();
