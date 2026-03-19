import logging
from typing import Any, Dict, Optional
from urllib.parse import urljoin

import requests
from requests import Session
import yaml


# helpers ----------------------------------------------------------------

def load_config(path: str = 'config.yaml') -> Dict[str, Any]:
   
    '''Load jenkins configuration from a YAML file.'''
    with open(path, 'r', encoding='utf-8') as f:
        data = yaml.safe_load(f)

    environment: str = data.get('environment', 'ci')
    jenkins_environment:str =  f'jenkins_{environment}'
    return data.get(jenkins_environment, {})


def create_client(cfg: Optional[Dict[str, Any]] = None, environment: str = 'ci') -> 'JenkinsClient':
    if cfg is None:
        cfg = load_config("config.yaml")

    # Construye el diccionario de cookies a partir de jsessionid + jsessionid_value
    cookies: Dict[str, str] = {}
    if cfg.get('jsessionid') and cfg.get('jsessionid_value'):
        cookies[cfg['jsessionid']] = cfg['jsessionid_value']

    # Si aparte defines 'cookies' en YAML (dict), las combinamos
    extra_cookies = cfg.get('cookies') or {}
    cookies.update(extra_cookies)

    return JenkinsClient(
        base_url=cfg['base_url'],
        verify=cfg.get('verify', True),
        timeout=cfg.get('timeout', 30),
        ca_bundle=cfg.get('certificate_path'),
        cookies=cookies
    )



# logging ----------------------------------------------------------------

def setup_logging(level: str = 'INFO') -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format='%(asctime)s [%(levelname)s] %(message)s',
    )


# client -----------------------------------------------------------------

class JenkinsClient:
    '''Minimal Jenkins REST API client.

    Authentication is performed with HTTP Basic auth using either a
    password or, preferably, an API token.  The token is expected to be
    passed to :class:JenkinsClient via the `api_token` parameter.  If
    both `password` and `api_token` are supplied the token is used.
    '''

    def __init__(
        self,
        base_url: str,
        verify: bool | str = True,
        timeout: int = 30,
        ca_bundle: Optional[str] = None,
        cookies: Optional[Dict[str, str]] = None
    ):
        if not base_url.endswith('/'):
            base_url += '/'
        self.base_url = base_url
        self.timeout = timeout
        self._cookies_dict = cookies or {}

        self.log = logging.getLogger('jenkins')

        self.session: Session = requests.Session()
        self.session.verify = verify
        
        #self.session.cookies.update(self.cookies)
        # Inyectar cookies de sesión (SSO) si vienen en config.yaml
        for k, v in self._cookies_dict.items():
            if v is not None:
                self.session.cookies.set(k, v)

        
        # Si viene ca_bundle (ruta a PEM), úsalo para verificar TLS del servidor
        if ca_bundle:
            self.session.verify = ca_bundle
        else:
            self.session.verify = verify

        self.session.headers.update({
            'User-Agent': 'JenkinsClient/1.0 (+python-requests)',
            'Accept': 'application/json, text/plain, */*',
        })

        # CSRF crumb cache (used when triggering jobs etc.)
        self._crumb_field: Optional[str] = None
        self._crumb_value: Optional[str] = None

    def api(self, path: str, method: str = 'GET', **kwargs: Any) -> Any:
        '''Generic helper for API calls.'''
        url = path if path.startswith('http') else urljoin(self.base_url, path)
        # inject crumb for state-changing methods
        if method.upper() in ('POST', 'PUT', 'DELETE'):
            headers = kwargs.get('headers', {})
            kwargs['headers'] = self._inject_crumb(headers)
        resp = self.session.request(method, url, timeout=self.timeout, **kwargs)
        resp.raise_for_status()
        ctype = resp.headers.get('content-type', '')
        if 'application/json' in ctype.lower():
            return resp.json()
        return resp.text

    def list_jobs(self) -> Any:
        return self.api('api/json?tree=jobs[name,color,url]')

    # simple authentication helpers --------------------------------------

    def is_authenticated(self) -> bool:
        try:
            self.api('me/api/json')
            return True
        except requests.HTTPError:
            return False

    def login(self) -> None:
        # with basic auth credentials provided at session creation, no
        # explicit login is required; just refresh crumb and verify we can
        # access the /me endpoint.
        if not self.is_authenticated():
            raise RuntimeError('Login failed using provided credentials')
        self.refresh_crumb()

    def trigger_job(self, name: str, params: Optional[Dict[str, Any]] = None) -> None:
        path = f'job/{name}/build'
        if params:
            path = f'job/{name}/buildWithParameters'
            self.api(path, method='POST', params=params)
        else:
            self.api(path, method='POST')

    # crumb utilities ------------------------------------------------------

    def refresh_crumb(self) -> None:
        resp = self.session.get(urljoin(self.base_url, 'crumbIssuer/api/json'), timeout=self.timeout)
        if resp.status_code == 200:
            data = resp.json()
            self._crumb_field = data.get('crumbRequestField', 'Jenkins-Crumb')
            self._crumb_value = data.get('crumb')
        else:
            self._crumb_field = None
            self._crumb_value = None

    def _inject_crumb(self, headers: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        h = dict(headers or {})
        if self._crumb_field and self._crumb_value:
            h[self._crumb_field] = self._crumb_value
        return h

    def me(self) -> Any:
        return self.api('me/api/json')

