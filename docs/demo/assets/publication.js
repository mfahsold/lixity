// A prepared website has no server: every API read belongs to its inline snapshot.
(function () {
  "use strict";
  var readOnly = document.body.dataset.readOnly === "true";
  var resources = new Map(), responses = new Map(), responseAliases = new Map(), localResources = new Set();
  var nativeFetch = window.fetch.bind(window);
  var base = new URL(document.baseURI);

  var snapshotRoot = "/api";
  function endpoint(route, query, root) {
    var prefix = root === undefined ? (document.body.dataset.api || "") : root;
    return prefix + "/" + route + (query ? "?" + query : "");
  }
  function canonical(value) {
    try {
      var url = new URL(value, base);
      if (url.origin !== base.origin || url.protocol !== base.protocol || url.username || url.password || url.hash ||
          !url.pathname.startsWith(snapshotRoot + "/")) return null;
      url.searchParams.sort();
      return url.pathname + url.search;
    } catch (_) { return null; }
  }
  function safeResource(value) {
    if (typeof value !== "string" || !value || /[\\?#:]/.test(value) || value.startsWith("/")) return null;
    try {
      var decoded = decodeURIComponent(value);
      if (decoded.split("/").some(function(part) { return !part || part === "." || part === ".."; }) ||
          /[\\?#:]/.test(decoded)) return null;
      var url = new URL(value, base);
      return url.href.startsWith(new URL(".", base).href) ? value : null;
    } catch (_) { return null; }
  }
  window.LixitySite = {
    readOnly: readOnly,
    endpoint: endpoint,
    snapshotEndpoint: function(route, parameters) {
      return endpoint(route, new URLSearchParams(parameters), snapshotRoot);
    },
    publication: null,
    resourceUrl: function(value) {
      var mapped = resources.get(canonical(value));
      if (mapped) return mapped;
      var relative = safeResource(value);
      return relative && localResources.has(new URL(relative, base).href) ? relative : null;
    },
  };
  if (!readOnly) return;

  try {
    var envelope = JSON.parse(document.getElementById("lixity-site-data").textContent);
    if (envelope.schema_version !== "lixity-read-only-site-data/1") throw new Error("Unknown website data format");
    window.LixitySite.publication = envelope.publication || null;
    Object.entries(envelope.responses || {}).forEach(function(entry) {
      var key = canonical(entry[0]);
      if (key) responses.set(key, entry[1]);
    });
    Object.entries(envelope.resources || {}).forEach(function(entry) {
      var key = canonical(entry[0]), relative = safeResource(entry[1]);
      if (!key || !relative) return;
      resources.set(key, relative);
      localResources.add(new URL(relative, base).href);
    });
    Object.entries(envelope.response_aliases || {}).forEach(function(entry) {
      var key = entry[0], target = entry[1];
      if (canonical(key) === key && !responses.has(key) && !resources.has(key) &&
          typeof target === "string" && responses.has(target)) responseAliases.set(key, target);
    });
  } catch (_) { /* An absent or invalid snapshot remains closed to all network reads. */ }

  window.fetch = async function(input, init) {
    var method = String(init && init.method || input && input.method || "GET").toUpperCase();
    var signal = init && init.signal || input && input.signal;
    if (signal && signal.aborted) throw signal.reason || new Error("Request aborted");
    if (method !== "GET") throw new Error("This website is read-only.");
    var value = typeof input === "string" || input instanceof URL ? String(input) : input.url;
    var key = canonical(value);
    var responseKey = key && (responseAliases.get(key) || key);
    if (responseKey && responses.has(responseKey)) {
      var payload = responses.get(responseKey);
      var markdown = key.startsWith("/api/research/matrix?") && new URL(value, base).searchParams.get("format") === "md";
      return new Response(markdown ? payload.text : JSON.stringify(payload), {
        status: 200, headers: {"Content-Type": markdown ? "text/markdown; charset=utf-8" : "application/json; charset=utf-8"},
      });
    }
    var resource = key && resources.get(key);
    var url = new URL(resource || value, base);
    if (localResources.has(url.href)) return nativeFetch(url.href, {method: "GET", signal: signal});
    throw new Error("This read is not included in the website snapshot.");
  };
})();

var preact=(()=>{var z=Object.defineProperty;var de=Object.getOwnPropertyDescriptor;var ye=Object.getOwnPropertyNames;var ge=Object.prototype.hasOwnProperty;var ve=(_,e)=>{for(var n in e)z(_,n,{get:e[n],enumerable:!0})},me=(_,e,n,u)=>{if(e&&typeof e=="object"||typeof e=="function")for(let i of ye(e))!ge.call(_,i)&&i!==n&&z(_,i,{get:()=>e[i],enumerable:!(u=de(e,i))||u.enumerable});return _};var ke=_=>me(z({},"__esModule",{value:!0}),_);var Ee={};ve(Ee,{Component:()=>N,Fragment:()=>E,cloneElement:()=>xe,createContext:()=>De,createElement:()=>we,createPortal:()=>$e,createRef:()=>Ce,h:()=>we,hydrate:()=>We,isValidElement:()=>oe,options:()=>h,render:()=>he,toChildArray:()=>pe});var h,te,oe,S,O,F,ue,A,ie,G,q,re,$=Symbol.for("pv"),I={},H=[],be=/^m(i|n|o|s|text|space)$/,J=Array.isArray,j=H.slice,P=Object.assign;function U(_){_&&_.parentNode&&_.remove()}function we(_,e,n){var u,i,t,r={},l=arguments.length;for(t in e)t=="key"?u=e[t]:t=="ref"&&typeof _!="function"?i=e[t]:r[t]=e[t];return l>2&&(r.children=l>3?j.call(arguments,2):n),W(_,r,u,i,null)}function xe(_,e,n){var u,i,t,r=P({},_.props),l=arguments.length;for(t in e)t=="key"?u=e[t]:t=="ref"&&typeof _.type!="function"?i=e[t]:r[t]=e[t];return l>2&&(r.children=l>3?j.call(arguments,2):n),W(_.type,r,u!==void 0?u:_.key,i!==void 0?i:_.ref,null)}function W(_,e,n,u,i){var t={type:_,props:e,key:n,ref:u,__k:null,__:null,__b:0,__e:null,__c:null,constructor:$,__v:i||++te,__i:-1,__u:0};return!i&&h.vnode&&h.vnode(t),t}function Ce(){return{current:null}}function E(_){return _.children}function N(_,e){this.props=_,this.context=e,this.__g=0}function D(_,e){if(e!=null){for(var n;e<_.__k.length;e++)if((n=_.__k[e])&&n.__e)return n.__e;if(typeof _.type!="function"||_.props.__P)return null}return _.__&&D(_.__,_.__i+1)}function V(_){(8&_.__g||(_.__g|=8,S.push(_),F++))&&O==h.debounceRendering||((O=h.debounceRendering)||queueMicrotask)(le)}function le(){try{for(var _,e,n,u,i,t,r,l=1;S.length;)if(h.__k&&h.__k(),S.length>l&&S.sort(ue),_=S.shift(),l=S.length,_&&8&_.__g&&(i=_.__P)&&(u=(e=_.__v).__e,t=[],r=[],(n=P({constructor:$},e)).__v=e.__v+1,h.vnode&&h.vnode(n),K(i,n,e,_.__n,i.namespaceURI,32&e.__u?[u]:null,t,u||D(e),32&e.__u,r),n.__v=e.__v,n.__.__k[n.__i]=n,ae(t,n,r),e.__=e.__e=null,n.__e!=u))for(;(n=n.__)&&n.__c&&!n.props.__P;)n.__e=null,n.__k.some(function(c){return c&&(n.__e=c.__e)})}finally{(F=S.length)&&(O||queueMicrotask)(le)}}function se(_,e,n,u,i,t,r,l,c,m,s){var v,d,o,p,k,a,y,f=u.__k||H;for(J(e)||(e=[e]),c=Se(n,e,f,c,a=e.length),v=0;v<a;v++)(o=n.__k[v])!=null&&(d=~o.__i&&f[o.__i]||I,o.__i=v,y=K(_,o,d,i,t,r,l,c,m,s),p=o.__e,(d.ref!=o.ref||8&d.__u)&&(d.ref&&Q(d.ref,null,o,d),o.ref&&s.push(o.ref,o.__c||p,o)),k=k||p,!(4&o.__u)||o.__v&&c&&c==d.__e&&typeof o.type=="function"?typeof o.type=="function"&&y!==void 0?c=y:p&&(c=p.nextSibling):c=ce(o,c,_,!d.__v),d.__&&(d.__=d.__e=null),o.__u&=-21);return n.__e=k,c}function Se(_,e,n,u,i){var t,r,l,c,m,s,v,d,o,p=n.length,k=p,a=0,y=0,f=_.__k=Array(i);for(t=0;t<i;t++)(r=e[t])!=null&&typeof r!="boolean"&&typeof r!="function"?(typeof r!="object"||r.constructor===String?r=f[t]=W(null,r):J(r)?r=f[t]=W(E,{children:r}):r.constructor===$&&r.__b?r=f[t]=W(r.type,r.props,r.key,r.ref,r.__v):f[t]=r,c=t+a,r.__=_,r.__b=_.__b+1,l=null,~(m=r.__i=Pe(r,n,c,k))&&(k--,(l=n[m])&&(l.__u|=2)),l&&l.__v?(r.__u|=16,m==c-1?a--:m==c+1?a++:m!=c&&(m>c?a--:a++,y=1)):(~m||(i>p?a--:i<p&&a++),typeof r.type!="function"&&(r.__u|=4))):f[t]=null;if(y){for(s=[],v=[],t=0;t<i;t++)if((r=f[t])&&16&r.__u){for(a=0,d=s.length;a<d;)s[o=a+d>>1]<r.__i?a=o+1:d=o;s[a]=r.__i,v[t]=a+1}for(a=s.length;t--;)v[t]&&(v[t]==a?a--:f[t].__u|=4)}if(k)for(t=0;t<p;t++)!(l=n[t])||2&l.__u||(l.__e==u&&(u=D(l)),X(l,l));return u}function ce(_,e,n,u){var i,t,r,l,c;if(typeof _.type=="function"){if(_.props.__P)return e;if(i=_.__k)for(t=0;t<i.length;t++)(r=i[t])&&(r.__=_,e=ce(r,e,n,!1));return e}for(e&&!e.parentNode&&(e=D(_))&&!e.parentNode&&(e=null),l=_.__e,c=e;c&&c.nodeType==8;)c=c.nextSibling;for(l!=c&&(!u&&n.moveBefore&&l.parentNode?n.moveBefore(l,e):n.insertBefore(l,e||null)),e=l;(e=e&&e.nextSibling)&&e.nodeType==8&&!e.data.startsWith("$s"););return e}function pe(_,e){return e=e||[],_!=null&&typeof _!="boolean"&&(J(_)?_.some(function(n){pe(n,e)}):e.push(_)),e}function Pe(_,e,n,u){var i,t=_.key,r=_.type,l=e[n],c=l&&!(2&l.__u);if(l===null&&t==null||c&&t==l.key&&r==l.type)return n;if(u>(c?1:0)){for(i=n-1;i>=0;i--)if((l=e[i])&&!(2&l.__u)&&t==l.key&&r==l.type)return i;for(i=n+1;i<e.length;i++)if((l=e[i])&&!(2&l.__u)&&t==l.key&&r==l.type)return i}return-1}function ne(_,e,n){n==null&&(n=""),e[0]=="-"?_.setProperty(e,n):_[e]=n}function L(_,e,n,u,i){var t,r;if(e=="style")if(typeof n=="string")_.style.cssText=n;else{if(typeof u=="string"&&(_.style.cssText=u=""),u)for(e in u)n&&e in n||ne(_.style,e);if(n)for(e in n)u&&n[e]===u[e]||ne(_.style,e,n[e])}else if(e[0]=="o"&&e[1]=="n")typeof n!="function"&&(n=null),(_.__e||(_.__e={}))[e]=n,n&&typeof u=="function"||(r=q[e]||(q[e]=Te(e)),(_.__a||(_.__a={}))[e]=G,t=e!=(e=e.replace(ie,"$1")),(e=e.slice(2))[0]<"a"&&(e=e.toLowerCase()),n?_.addEventListener(e,r,t):_.removeEventListener(e,r,t));else{if(i=="http://www.w3.org/2000/svg")e=e.replace(/xlink(H|:h)/,"h").replace(/sName$/,"s");else if(e!="width"&&e!="height"&&e!="href"&&e!="list"&&e!="form"&&e!="tabIndex"&&e!="download"&&e!="rowSpan"&&e!="colSpan"&&e!="role"&&e!="popover"&&e in _)try{return void(_[e]=n??"")}catch{}if(typeof n=="function")return;n==null||n===!1&&e[4]!="-"?_.removeAttribute(e):_.setAttribute(e,e=="popover"&&n==1?"":n)}}function Te(_){return function(e){var n=this.__e;if(n){if(n=n[_],e[A]==null)e[A]=G++;else if(e[A]<this.__a[_])return;return n(h.event?h.event(e):e)}}}function K(_,e,n,u,i,t,r,l,c,m){var s,v,d,o,p,k,a,y,f,b,g,B,Y,Z,T,ee,C,M,x=e.type;if(e.constructor!==$)return null;128&n.__u&&(c=32&n.__u,s=n.__c.__z)&&(e.__u|=c,v=t=[],s.nodeType==8?l=R(s,t):t.push(s),l=t[0]||l),(s=h.__b)&&s(e);e:if(typeof x=="function"){d=r.length;try{if(y=e.props,f=(s=x.prototype)&&s.render,b=(s=x.contextType)&&u[s.__c],g=s?b?b.props.value:s.__:u,(o=n.__c)?(e.__c=o,2&o.__g&&(o.__g|=1)):(f?e.__c=o=new x(y,g):(e.__c=o=new N(y,g),o.constructor=x,o.render=Ue),b&&b.sub(o),o.state||(o.state={}),o.__n=u,o.__g|=8,o.__h=[],o.__k=[]),f&&(o.__s||(o.__s=o.state),x.getDerivedStateFromProps&&(o.__s==o.state&&(o.__s=P({},o.__s)),P(o.__s,x.getDerivedStateFromProps(y,o.__s)))),p=o.props,k=o.state,o.__v=e,n.__c){if(y!==p&&f&&!x.getDerivedStateFromProps&&o.componentWillReceiveProps&&o.componentWillReceiveProps(y,g),e.__v==n.__v&&!(8&o.__g)||!(4&o.__g)&&o.shouldComponentUpdate&&o.shouldComponentUpdate(y,o.__s,g)===!1){e.__v!=n.__v&&(o.props=y,o.state=o.__s,o.__g&=-9),e.__e=n.__e,e.__k=n.__k,e.__k.some(function(w){w&&(w.__=e)}),H.push.apply(o.__h,o.__k),o.__k=[],o.__h.length&&r.push(o),l=D(n);break e}o.componentWillUpdate&&o.componentWillUpdate(y,o.__s,g),f&&o.componentDidUpdate&&o.__h.push(function(){o.componentDidUpdate(p,k,a)})}else f&&!x.getDerivedStateFromProps&&o.componentWillMount&&o.componentWillMount(),f&&o.componentDidMount&&o.__h.push(o.componentDidMount);o.context=g,o.props=y,o.__P=_,o.__g&=-5,B=h.__r,Y=f?1:25;do o.__g&=-9,B&&B(e),s=o.render(o.props,o.state=o.__s,o.context);while(8&o.__g&&--Y);f&&(H.push.apply(o.__h,o.__k),o.__k=[]),o.state=o.__s,o.getChildContext&&(u=P({},u,o.getChildContext())),f&&n.__c&&o.getSnapshotBeforeUpdate&&(a=o.getSnapshotBeforeUpdate(p,k)),Z=s&&s.type===E&&s.key==null?s.props.children:s,y.__P&&(s=l,i=(_=y.__P).namespaceURI,c=t=null,n.props&&n.props.__P!=_&&(n.__k.some(function(w){w&&X(w,w)}),n.__k=null),l=n.__k&&D(n,0)),l=se(_,Z,e,n,u,i,t,r,l,c,m),y.__P&&(e.__e=null,l=s),e.__u&=-161,v&&v.some(U),o.__h.length&&r.push(o),1&o.__g&&(o.__g&=-4)}catch(w){if(r.length=d,e.__v=null,c||t)if(w&&w.then){if(e.__u|=128|c,t){for(~(C=t.indexOf(l||void 0))||(C=t.length);(M=t[C-1])&&M.nodeType==8;)C--;for(;C<t.length;C++)if(M=t[C])if(t[C]=null,T){if(M==ee)break}else{if(M.nodeType!=8)break;M.data.startsWith("$s")&&(ee=R(T=M))}}if(!T){for(;l&&l.nodeType==8&&l.nextSibling;)l=l.nextSibling;T=l}(s=R(T=e.__c.__z||(e.__c.__z=T)))?(e.__e=T,l=s):e.__e=l,l=l&&l.nextSibling}else t&&t.some(U);else e.__e=n.__e;e.__k||(e.__k=n.__k||[]),e.__k.some(function(_e){_e&&(_e.__=e)}),w&&w.then||fe(e),(s=n.__c)&&s.__v!=e&&((e.__c=s).__v=e),h.__e(w,e,n)}}else l=e.__e=Me(n.__e,e,n,u,i,t,r,c,m,_);return(s=h.diffed)&&s(e),l}function R(_,e){if(_&&_.nodeType==8&&_.data.startsWith("$s"))for(var n=1;_=_.nextSibling;){if(_.nodeType==8){if(_.data.startsWith("$s"))n++;else if(_.data.startsWith("/$s")&&!--n)return _}e&&e.push(_)}}function fe(_){_&&(_.__c&&(_.__c.__g|=4),_.__k&&_.__k.some(fe))}function ae(_,e,n){for(var u=0;u<n.length;)Q(n[u++],n[u++],n[u++]);h.__c&&h.__c(e,_),_.some(function(i){try{_=i.__h,i.__h=[],_.some(function(t){t.call(i)})}catch(t){h.__e(t,i.__v)}})}function Me(_,e,n,u,i,t,r,l,c,m){var s,v,d,o,p,k,a,y,f=n.props||I,b=e.props,g=e.type;if(g=="svg"?i="http://www.w3.org/2000/svg":g=="math"?i="http://www.w3.org/1998/Math/MathML":i||(i="http://www.w3.org/1999/xhtml"),t){for(s=0;s<t.length;s++)if((p=t[s])&&(g?p.localName==g:p.nodeType==3)){_=p,t[s]=null;break}}if(!_){if(y=m.ownerDocument||document,!g)return y.createTextNode(b);_=y.createElementNS(i,g,b.is?b:m),l&&(h.__m&&h.__m(e,t),l=!1),t=null}if(g){if(m=g=="template"&&_.content||_,t=g=="textarea"&&b.defaultValue!=null?null:t&&j.call(m.childNodes),!l&&t)for(f={},s=0;s<_.attributes.length;s++)f[(p=_.attributes[s]).name]=p.value;for(s in f)p=f[s],s=="dangerouslySetInnerHTML"?d=p:s=="children"||s in b||s=="value"&&"defaultValue"in b||s=="checked"&&"defaultChecked"in b||L(_,s,null,p,i);for(s in b)p=b[s],s=="children"?o=p:s=="dangerouslySetInnerHTML"?v=p:s=="value"?k=p:s=="checked"?a=p:l&&typeof p!="function"||f[s]===p||L(_,s,p,f[s],i);v?(l||d&&(v.__html==d.__html||v.__html==_.innerHTML)||(_.innerHTML=v.__html),e.__k=[]):(d&&(_.textContent=""),(g=="foreignObject"||i=="http://www.w3.org/1998/Math/MathML"&&be.test(g))&&(i="http://www.w3.org/1999/xhtml"),se(m,o,e,n,u,i,t,r,t?t[0]:n.__k&&D(n,0),l,c),t&&t.some(U)),l&&g!="textarea"||(s="value",g=="progress"&&k==null?_.removeAttribute(s):k==null||k===_[s]&&(g!="progress"||k)||L(_,s,k,f[s],i),s="checked",a!=null&&a!=_[s]&&L(_,s,a,f[s],i))}else f===b||l&&_.data==b||(_.data=b);return _}function Q(_,e,n,u){try{typeof _=="function"?e?e.__x=_(e)||1:u&&(u=u.__c||u.__e)&&(e=u.__x)&&(u.__x=null,typeof e=="function"?e():_(null)):_.current=e}catch(i){h.__e(i,n)}}function X(_,e,n){var u,i,t,r;if(h.unmount&&h.unmount(_),!(u=_.ref)||u.current&&u.current!=_.__e||Q(u,null,e,_),u=_.__c){if(u.componentWillUnmount)try{u.componentWillUnmount()}catch(l){h.__e(l,e)}u.__P=u.__n=null}if(u=_.__k)for(r=0;r<u.length;r++)u[r]&&X(u[r],e,typeof _.type!="function"||n&&!_.props.__P);n||((u=_.__c)&&(u=u.__z)&&(i=R(u,t=[]))&&(u==_.__e&&t.some(U),U(i),U(u)),U(_.__e)),_.__e=_.__c=_.__=null}function Ue(_,e,n){return this.constructor(_,n)}function he(_,e){var n,u,i,t;h.__&&h.__(_,e),e.nodeType==9&&(e=e.documentElement),u=(n=_&&32&_.__u)?null:e.__k,e.__k=W(E,{children:[_]}),i=[],t=[],K(e,e.__k,u||I,I,e.namespaceURI,u?null:e.firstChild?j.call(e.childNodes):null,i,u?u.__e:e.firstChild,n,t),ae(i,e.__k,t),e.__k.props.children=null}function We(_,e){_&&typeof _=="object"&&(_.__u|=32),he(_,e)}function De(_){function e(n){var u,i;return this.getChildContext||(u=new Set,(i={})[e.__c]=this,this.getChildContext=function(){return i},this.shouldComponentUpdate=function(t){this.props.value!=t.value&&u.forEach(function(r){r.__g|=4,V(r)})},this.sub=function(t){u.add(t);var r=t.componentWillUnmount;t.componentWillUnmount=function(){u.delete(t),r&&r.call(t)}}),n.children}return e.__c="__cC"+re++,e.__=_,e.Provider=(e.Consumer=function(n,u){return n.children(u)}).contextType=e,e}function Ne(_){return _.children}function $e(_,e){return W(Ne,{__P:e,children:_})}h={__e:function(_,e,n,u){for(var i,t,r;e=e.__;)if((i=e.__c)&&(e=i.__v)&&!(1&i.__g)){i.__g|=4;try{if((r=(t=i.constructor)&&t.getDerivedStateFromError)&&i.setState(t.getDerivedStateFromError(_)),i.componentDidCatch&&(i.componentDidCatch(_,u||{}),r=1),r&&8&i.__g)return void(i.__g|=2)}catch(l){_=l}}throw F=0,_}},te=0,oe=function(_){return _!=null&&_.constructor===$},N.prototype.setState=function(_,e){var n=this.__s;n&&n!=this.state||(n=this.__s=P({},this.state)),typeof _=="function"&&(_=_(P({},n),this.props)),_&&(P(n,_),this.__v&&(e&&this.__k.push(e),V(this)))},N.prototype.forceUpdate=function(_){this.__v&&(this.__g|=4,_&&this.__h.push(_),V(this))},N.prototype.render=E,S=[],F=0,ue=function(_,e){return _.__v.__b-e.__v.__b},A=Symbol(),ie=/(PointerCapture)$|Capture$/i,G=0,q={},re=0;return ke(Ee);})();

!function(n,e){"object"==typeof exports&&"undefined"!=typeof module?module.exports=e():"function"==typeof define&&define.amd?define(e):n.htm=e()}(this,function(){var n=function(e,t,u,s){var r;t[0]=0;for(var p=1;p<t.length;p++){var h=t[p++],o=t[p]?(t[0]|=h?1:2,u[t[p++]]):t[++p];3===h?s[0]=o:4===h?s[1]=Object.assign(s[1]||{},o):5===h?(s[1]=s[1]||{})[t[++p]]=o:6===h?s[1][t[++p]]+=o+"":h?(r=e.apply(o,n(e,o,u,["",null])),s.push(r),o[0]?t[0]|=2:(t[p-2]=0,t[p]=r)):s.push(o)}return s},e=new Map;return function(t){var u=e.get(this);return u||(u=new Map,e.set(this,u)),(u=n(this,u.get(t)||(u.set(t,u=function(n){for(var e,t,u=1,s="",r="",p=[0],h=function(n){1===u&&(n||(s=s.replace(/^\s*\n\s*|\s*\n\s*$/g,"")))?p.push(0,n,s):3===u&&(n||s)?(p.push(3,n,s),u=2):2===u&&"..."===s&&n?p.push(4,n,0):2===u&&s&&!n?p.push(5,0,!0,s):u>=5&&((s||!n&&5===u)&&(p.push(u,0,s,t),u=6),n&&(p.push(u,n,0,t),u=6)),s=""},o=0;o<n.length;o++){o&&(1===u&&h(),h(o));for(var f=0;f<n[o].length;f++)e=n[o][f],1===u?"<"===e?(h(),p=[p],u=3):s+=e:4===u?"--"===s&&">"===e?(u=1,s=""):s=e+s[0]:r?e===r?r="":s+=e:'"'===e||"'"===e?r=e:">"===e?(h(),u=1):u&&("="===e?(u=5,t=s,s=""):"/"===e&&(u<5||">"===n[o][f+1])?(h(),3===u&&(p=p[0]),u=p,(p=p[0]).push(2,0,u),u=0):" "===e||"\t"===e||"\n"===e||"\r"===e?(h(),u=2):s+=e),3===u&&"!--"===s&&(u=4,p=p[0])}return h(),p}(t)),u),arguments,[])).length>1?u:u[0]}});

/*!
  * PhotoSwipe 5.4.4 - https://photoswipe.com
  * (c) 2024 Dmytro Semenov
  */
!function(t,i){"object"==typeof exports&&"undefined"!=typeof module?module.exports=i():"function"==typeof define&&define.amd?define(i):(t="undefined"!=typeof globalThis?globalThis:t||self).PhotoSwipe=i()}(this,(function(){"use strict";function t(t,i,s){const h=document.createElement(i);return t&&(h.className=t),s&&s.appendChild(h),h}function i(t,i){return t.x=i.x,t.y=i.y,void 0!==i.id&&(t.id=i.id),t}function s(t){t.x=Math.round(t.x),t.y=Math.round(t.y)}function h(t,i){const s=Math.abs(t.x-i.x),h=Math.abs(t.y-i.y);return Math.sqrt(s*s+h*h)}function e(t,i){return t.x===i.x&&t.y===i.y}function n(t,i,s){return Math.min(Math.max(t,i),s)}function o(t,i,s){let h=`translate3d(${t}px,${i||0}px,0)`;return void 0!==s&&(h+=` scale3d(${s},${s},1)`),h}function r(t,i,s,h){t.style.transform=o(i,s,h)}function a(t,i,s,h){t.style.transition=i?`${i} ${s}ms ${h||"cubic-bezier(.4,0,.22,1)"}`:"none"}function l(t,i,s){t.style.width="number"==typeof i?`${i}px`:i,t.style.height="number"==typeof s?`${s}px`:s}const c="idle",d="loading",u="loaded",p="error";function m(){return!(!navigator.vendor||!navigator.vendor.match(/apple/i))}let v=!1;try{window.addEventListener("test",null,Object.defineProperty({},"passive",{get:()=>{v=!0}}))}catch(t){}class f{constructor(){this.t=[]}add(t,i,s,h){this.i(t,i,s,h)}remove(t,i,s,h){this.i(t,i,s,h,!0)}removeAll(){this.t.forEach((t=>{this.i(t.target,t.type,t.listener,t.passive,!0,!0)})),this.t=[]}i(t,i,s,h,e,n){if(!t)return;const o=e?"removeEventListener":"addEventListener";i.split(" ").forEach((i=>{if(i){n||(e?this.t=this.t.filter((h=>h.type!==i||h.listener!==s||h.target!==t)):this.t.push({target:t,type:i,listener:s,passive:h}));const r=!!v&&{passive:h||!1};t[o](i,s,r)}}))}}function w(t,i){if(t.getViewportSizeFn){const s=t.getViewportSizeFn(t,i);if(s)return s}return{x:document.documentElement.clientWidth,y:window.innerHeight}}function g(t,i,s,h,e){let n=0;if(i.paddingFn)n=i.paddingFn(s,h,e)[t];else if(i.padding)n=i.padding[t];else{const s="padding"+t[0].toUpperCase()+t.slice(1);i[s]&&(n=i[s])}return Number(n)||0}function y(t,i,s,h){return{x:i.x-g("left",t,i,s,h)-g("right",t,i,s,h),y:i.y-g("top",t,i,s,h)-g("bottom",t,i,s,h)}}class _{constructor(t){this.slide=t,this.currZoomLevel=1,this.center={x:0,y:0},this.max={x:0,y:0},this.min={x:0,y:0}}update(t){this.currZoomLevel=t,this.slide.width?(this.o("x"),this.o("y"),this.slide.pswp.dispatch("calcBounds",{slide:this.slide})):this.reset()}o(t){const{pswp:i}=this.slide,s=this.slide["x"===t?"width":"height"]*this.currZoomLevel,h=g("x"===t?"left":"top",i.options,i.viewportSize,this.slide.data,this.slide.index),e=this.slide.panAreaSize[t];this.center[t]=Math.round((e-s)/2)+h,this.max[t]=s>e?Math.round(e-s)+h:this.center[t],this.min[t]=s>e?h:this.center[t]}reset(){this.center.x=0,this.center.y=0,this.max.x=0,this.max.y=0,this.min.x=0,this.min.y=0}correctPan(t,i){return n(i,this.max[t],this.min[t])}}class x{constructor(t,i,s,h){this.pswp=h,this.options=t,this.itemData=i,this.index=s,this.panAreaSize=null,this.elementSize=null,this.fit=1,this.fill=1,this.vFill=1,this.initial=1,this.secondary=1,this.max=1,this.min=1}update(t,i,s){const h={x:t,y:i};this.elementSize=h,this.panAreaSize=s;const e=s.x/h.x,n=s.y/h.y;this.fit=Math.min(1,e<n?e:n),this.fill=Math.min(1,e>n?e:n),this.vFill=Math.min(1,n),this.initial=this.l(),this.secondary=this.u(),this.max=Math.max(this.initial,this.secondary,this.p()),this.min=Math.min(this.fit,this.initial,this.secondary),this.pswp&&this.pswp.dispatch("zoomLevelsUpdate",{zoomLevels:this,slideData:this.itemData})}m(t){const i=t+"ZoomLevel",s=this.options[i];if(s)return"function"==typeof s?s(this):"fill"===s?this.fill:"fit"===s?this.fit:Number(s)}u(){let t=this.m("secondary");return t||(t=Math.min(1,3*this.fit),this.elementSize&&t*this.elementSize.x>4e3&&(t=4e3/this.elementSize.x),t)}l(){return this.m("initial")||this.fit}p(){return this.m("max")||Math.max(1,4*this.fit)}}class b{constructor(i,s,h){this.data=i,this.index=s,this.pswp=h,this.isActive=s===h.currIndex,this.currentResolution=0,this.panAreaSize={x:0,y:0},this.pan={x:0,y:0},this.isFirstSlide=this.isActive&&!h.opener.isOpen,this.zoomLevels=new x(h.options,i,s,h),this.pswp.dispatch("gettingData",{slide:this,data:this.data,index:s}),this.content=this.pswp.contentLoader.getContentBySlide(this),this.container=t("pswp__zoom-wrap","div"),this.holderElement=null,this.currZoomLevel=1,this.width=this.content.width,this.height=this.content.height,this.heavyAppended=!1,this.bounds=new _(this),this.prevDisplayedWidth=-1,this.prevDisplayedHeight=-1,this.pswp.dispatch("slideInit",{slide:this})}setIsActive(t){t&&!this.isActive?this.activate():!t&&this.isActive&&this.deactivate()}append(t){this.holderElement=t,this.container.style.transformOrigin="0 0",this.data&&(this.calculateSize(),this.load(),this.updateContentSize(),this.appendHeavy(),this.holderElement.appendChild(this.container),this.zoomAndPanToInitial(),this.pswp.dispatch("firstZoomPan",{slide:this}),this.applyCurrentZoomPan(),this.pswp.dispatch("afterSetContent",{slide:this}),this.isActive&&this.activate())}load(){this.content.load(!1),this.pswp.dispatch("slideLoad",{slide:this})}appendHeavy(){const{pswp:t}=this;!this.heavyAppended&&t.opener.isOpen&&!t.mainScroll.isShifted()&&(this.isActive,1)&&(this.pswp.dispatch("appendHeavy",{slide:this}).defaultPrevented||(this.heavyAppended=!0,this.content.append(),this.pswp.dispatch("appendHeavyContent",{slide:this})))}activate(){this.isActive=!0,this.appendHeavy(),this.content.activate(),this.pswp.dispatch("slideActivate",{slide:this})}deactivate(){this.isActive=!1,this.content.deactivate(),this.currZoomLevel!==this.zoomLevels.initial&&this.calculateSize(),this.currentResolution=0,this.zoomAndPanToInitial(),this.applyCurrentZoomPan(),this.updateContentSize(),this.pswp.dispatch("slideDeactivate",{slide:this})}destroy(){this.content.hasSlide=!1,this.content.remove(),this.container.remove(),this.pswp.dispatch("slideDestroy",{slide:this})}resize(){this.currZoomLevel!==this.zoomLevels.initial&&this.isActive?(this.calculateSize(),this.bounds.update(this.currZoomLevel),this.panTo(this.pan.x,this.pan.y)):(this.calculateSize(),this.currentResolution=0,this.zoomAndPanToInitial(),this.applyCurrentZoomPan(),this.updateContentSize())}updateContentSize(t){const i=this.currentResolution||this.zoomLevels.initial;if(!i)return;const s=Math.round(this.width*i)||this.pswp.viewportSize.x,h=Math.round(this.height*i)||this.pswp.viewportSize.y;(this.sizeChanged(s,h)||t)&&this.content.setDisplayedSize(s,h)}sizeChanged(t,i){return(t!==this.prevDisplayedWidth||i!==this.prevDisplayedHeight)&&(this.prevDisplayedWidth=t,this.prevDisplayedHeight=i,!0)}getPlaceholderElement(){var t;return null===(t=this.content.placeholder)||void 0===t?void 0:t.element}zoomTo(t,i,h,e){const{pswp:o}=this;if(!this.isZoomable()||o.mainScroll.isShifted())return;o.dispatch("beforeZoomTo",{destZoomLevel:t,centerPoint:i,transitionDuration:h}),o.animations.stopAllPan();const r=this.currZoomLevel;e||(t=n(t,this.zoomLevels.min,this.zoomLevels.max)),this.setZoomLevel(t),this.pan.x=this.calculateZoomToPanOffset("x",i,r),this.pan.y=this.calculateZoomToPanOffset("y",i,r),s(this.pan);const a=()=>{this.v(t),this.applyCurrentZoomPan()};h?o.animations.startTransition({isPan:!0,name:"zoomTo",target:this.container,transform:this.getCurrentTransform(),onComplete:a,duration:h,easing:o.options.easing}):a()}toggleZoom(t){this.zoomTo(this.currZoomLevel===this.zoomLevels.initial?this.zoomLevels.secondary:this.zoomLevels.initial,t,this.pswp.options.zoomAnimationDuration)}setZoomLevel(t){this.currZoomLevel=t,this.bounds.update(this.currZoomLevel)}calculateZoomToPanOffset(t,i,s){if(0===this.bounds.max[t]-this.bounds.min[t])return this.bounds.center[t];i||(i=this.pswp.getViewportCenterPoint()),s||(s=this.zoomLevels.initial);const h=this.currZoomLevel/s;return this.bounds.correctPan(t,(this.pan[t]-i[t])*h+i[t])}panTo(t,i){this.pan.x=this.bounds.correctPan("x",t),this.pan.y=this.bounds.correctPan("y",i),this.applyCurrentZoomPan()}isPannable(){return Boolean(this.width)&&this.currZoomLevel>this.zoomLevels.fit}isZoomable(){return Boolean(this.width)&&this.content.isZoomable()}applyCurrentZoomPan(){this.g(this.pan.x,this.pan.y,this.currZoomLevel),this===this.pswp.currSlide&&this.pswp.dispatch("zoomPanUpdate",{slide:this})}zoomAndPanToInitial(){this.currZoomLevel=this.zoomLevels.initial,this.bounds.update(this.currZoomLevel),i(this.pan,this.bounds.center),this.pswp.dispatch("initialZoomPan",{slide:this})}g(t,i,s){s/=this.currentResolution||this.zoomLevels.initial,r(this.container,t,i,s)}calculateSize(){const{pswp:t}=this;i(this.panAreaSize,y(t.options,t.viewportSize,this.data,this.index)),this.zoomLevels.update(this.width,this.height,this.panAreaSize),t.dispatch("calcSlideSize",{slide:this})}getCurrentTransform(){const t=this.currZoomLevel/(this.currentResolution||this.zoomLevels.initial);return o(this.pan.x,this.pan.y,t)}v(t){t!==this.currentResolution&&(this.currentResolution=t,this.updateContentSize(),this.pswp.dispatch("resolutionChanged"))}}class S{constructor(t){this.gestures=t,this.pswp=t.pswp,this.startPan={x:0,y:0}}start(){this.pswp.currSlide&&i(this.startPan,this.pswp.currSlide.pan),this.pswp.animations.stopAll()}change(){const{p1:t,prevP1:i,dragAxis:h}=this.gestures,{currSlide:e}=this.pswp;if("y"===h&&this.pswp.options.closeOnVerticalDrag&&e&&e.currZoomLevel<=e.zoomLevels.fit&&!this.gestures.isMultitouch){const s=e.pan.y+(t.y-i.y);if(!this.pswp.dispatch("verticalDrag",{panY:s}).defaultPrevented){this._("y",s,.6);const t=1-Math.abs(this.S(e.pan.y));this.pswp.applyBgOpacity(t),e.applyCurrentZoomPan()}}else{this.M("x")||(this.M("y"),e&&(s(e.pan),e.applyCurrentZoomPan()))}}end(){const{velocity:t}=this.gestures,{mainScroll:i,currSlide:s}=this.pswp;let h=0;if(this.pswp.animations.stopAll(),i.isShifted()){const s=(i.x-i.getCurrSlideX())/this.pswp.viewportSize.x;t.x<-.5&&s<0||t.x<.1&&s<-.5?(h=1,t.x=Math.min(t.x,0)):(t.x>.5&&s>0||t.x>-.1&&s>.5)&&(h=-1,t.x=Math.max(t.x,0)),i.moveIndexBy(h,!0,t.x)}s&&s.currZoomLevel>s.zoomLevels.max||this.gestures.isMultitouch?this.gestures.zoomLevels.correctZoomPan(!0):(this.P("x"),this.P("y"))}P(t){const{velocity:i}=this.gestures,{currSlide:s}=this.pswp;if(!s)return;const{pan:h,bounds:e}=s,o=h[t],r=this.pswp.bgOpacity<1&&"y"===t,a=o+function(t,i){return t*i/(1-i)}(i[t],.995);if(r){const t=this.S(o),i=this.S(a);if(t<0&&i<-.4||t>0&&i>.4)return void this.pswp.close()}const l=e.correctPan(t,a);if(o===l)return;const c=l===a?1:.82,d=this.pswp.bgOpacity,u=l-o;this.pswp.animations.startSpring({name:"panGesture"+t,isPan:!0,start:o,end:l,velocity:i[t],dampingRatio:c,onUpdate:i=>{if(r&&this.pswp.bgOpacity<1){const t=1-(l-i)/u;this.pswp.applyBgOpacity(n(d+(1-d)*t,0,1))}h[t]=Math.floor(i),s.applyCurrentZoomPan()}})}M(t){const{p1:i,dragAxis:s,prevP1:h,isMultitouch:e}=this.gestures,{currSlide:n,mainScroll:o}=this.pswp,r=i[t]-h[t],a=o.x+r;if(!r||!n)return!1;if("x"===t&&!n.isPannable()&&!e)return o.moveTo(a,!0),!0;const{bounds:l}=n,c=n.pan[t]+r;if(this.pswp.options.allowPanToNext&&"x"===s&&"x"===t&&!e){const i=o.getCurrSlideX(),s=o.x-i,h=r>0,e=!h;if(c>l.min[t]&&h){if(l.min[t]<=this.startPan[t])return o.moveTo(a,!0),!0;this._(t,c)}else if(c<l.max[t]&&e){if(this.startPan[t]<=l.max[t])return o.moveTo(a,!0),!0;this._(t,c)}else if(0!==s){if(s>0)return o.moveTo(Math.max(a,i),!0),!0;if(s<0)return o.moveTo(Math.min(a,i),!0),!0}else this._(t,c)}else"y"===t&&(o.isShifted()||l.min.y===l.max.y)||this._(t,c);return!1}S(t){var i,s;return(t-(null!==(i=null===(s=this.pswp.currSlide)||void 0===s?void 0:s.bounds.center.y)&&void 0!==i?i:0))/(this.pswp.viewportSize.y/3)}_(t,i,s){const{currSlide:h}=this.pswp;if(!h)return;const{pan:e,bounds:n}=h;if(n.correctPan(t,i)!==i||s){const h=Math.round(i-e[t]);e[t]+=h*(s||.35)}else e[t]=i}}function z(t,i,s){return t.x=(i.x+s.x)/2,t.y=(i.y+s.y)/2,t}class M{constructor(t){this.gestures=t,this.C={x:0,y:0},this.T={x:0,y:0},this.A={x:0,y:0},this.D=!1,this.I=1}start(){const{currSlide:t}=this.gestures.pswp;t&&(this.I=t.currZoomLevel,i(this.C,t.pan)),this.gestures.pswp.animations.stopAllPan(),this.D=!1}change(){const{p1:t,startP1:i,p2:s,startP2:e,pswp:n}=this.gestures,{currSlide:o}=n;if(!o)return;const r=o.zoomLevels.min,a=o.zoomLevels.max;if(!o.isZoomable()||n.mainScroll.isShifted())return;z(this.T,i,e),z(this.A,t,s);let l=1/h(i,e)*h(t,s)*this.I;if(l>o.zoomLevels.initial+o.zoomLevels.initial/15&&(this.D=!0),l<r)if(n.options.pinchToClose&&!this.D&&this.I<=o.zoomLevels.initial){const t=1-(r-l)/(r/1.2);n.dispatch("pinchClose",{bgOpacity:t}).defaultPrevented||n.applyBgOpacity(t)}else l=r-.15*(r-l);else l>a&&(l=a+.05*(l-a));o.pan.x=this.L("x",l),o.pan.y=this.L("y",l),o.setZoomLevel(l),o.applyCurrentZoomPan()}end(){const{pswp:t}=this.gestures,{currSlide:i}=t;(!i||i.currZoomLevel<i.zoomLevels.initial)&&!this.D&&t.options.pinchToClose?t.close():this.correctZoomPan()}L(t,i){const s=i/this.I;return this.A[t]-(this.T[t]-this.C[t])*s}correctZoomPan(t){const{pswp:s}=this.gestures,{currSlide:h}=s;if(null==h||!h.isZoomable())return;0===this.A.x&&(t=!0);const o=h.currZoomLevel;let r,a=!0;o<h.zoomLevels.initial?r=h.zoomLevels.initial:o>h.zoomLevels.max?r=h.zoomLevels.max:(a=!1,r=o);const l=s.bgOpacity,c=s.bgOpacity<1,d=i({x:0,y:0},h.pan);let u=i({x:0,y:0},d);t&&(this.A.x=0,this.A.y=0,this.T.x=0,this.T.y=0,this.I=o,i(this.C,d)),a&&(u={x:this.L("x",r),y:this.L("y",r)}),h.setZoomLevel(r),u={x:h.bounds.correctPan("x",u.x),y:h.bounds.correctPan("y",u.y)},h.setZoomLevel(o);const p=!e(u,d);if(!p&&!a&&!c)return h.v(r),void h.applyCurrentZoomPan();s.animations.stopAllPan(),s.animations.startSpring({isPan:!0,start:0,end:1e3,velocity:0,dampingRatio:1,naturalFrequency:40,onUpdate:t=>{if(t/=1e3,p||a){if(p&&(h.pan.x=d.x+(u.x-d.x)*t,h.pan.y=d.y+(u.y-d.y)*t),a){const i=o+(r-o)*t;h.setZoomLevel(i)}h.applyCurrentZoomPan()}c&&s.bgOpacity<1&&s.applyBgOpacity(n(l+(1-l)*t,0,1))},onComplete:()=>{h.v(r),h.applyCurrentZoomPan()}})}}function P(t){return!!t.target.closest(".pswp__container")}class C{constructor(t){this.gestures=t}click(t,i){const s=i.target.classList,h=s.contains("pswp__img"),e=s.contains("pswp__item")||s.contains("pswp__zoom-wrap");h?this.k("imageClick",t,i):e&&this.k("bgClick",t,i)}tap(t,i){P(i)&&this.k("tap",t,i)}doubleTap(t,i){P(i)&&this.k("doubleTap",t,i)}k(t,i,s){var h;const{pswp:e}=this.gestures,{currSlide:n}=e,o=t+"Action",r=e.options[o];if(!e.dispatch(o,{point:i,originalEvent:s}).defaultPrevented)if("function"!=typeof r)switch(r){case"close":case"next":e[r]();break;case"zoom":null==n||n.toggleZoom(i);break;case"zoom-or-close":null!=n&&n.isZoomable()&&n.zoomLevels.secondary!==n.zoomLevels.initial?n.toggleZoom(i):e.options.clickToCloseNonZoomable&&e.close();break;case"toggle-controls":null===(h=this.gestures.pswp.element)||void 0===h||h.classList.toggle("pswp--ui-visible")}else r.call(e,i,s)}}class T{constructor(t){this.pswp=t,this.dragAxis=null,this.p1={x:0,y:0},this.p2={x:0,y:0},this.prevP1={x:0,y:0},this.prevP2={x:0,y:0},this.startP1={x:0,y:0},this.startP2={x:0,y:0},this.velocity={x:0,y:0},this.Z={x:0,y:0},this.B={x:0,y:0},this.F=0,this.O=[],this.R="ontouchstart"in window,this.N=!!window.PointerEvent,this.supportsTouch=this.R||this.N&&navigator.maxTouchPoints>1,this.F=0,this.U=0,this.V=!1,this.isMultitouch=!1,this.isDragging=!1,this.isZooming=!1,this.raf=null,this.G=null,this.supportsTouch||(t.options.allowPanToNext=!1),this.drag=new S(this),this.zoomLevels=new M(this),this.tapHandler=new C(this),t.on("bindEvents",(()=>{t.events.add(t.scrollWrap,"click",this.$.bind(this)),this.N?this.q("pointer","down","up","cancel"):this.R?(this.q("touch","start","end","cancel"),t.scrollWrap&&(t.scrollWrap.ontouchmove=()=>{},t.scrollWrap.ontouchend=()=>{})):this.q("mouse","down","up")}))}q(t,i,s,h){const{pswp:e}=this,{events:n}=e,o=h?t+h:"";n.add(e.scrollWrap,t+i,this.onPointerDown.bind(this)),n.add(window,t+"move",this.onPointerMove.bind(this)),n.add(window,t+s,this.onPointerUp.bind(this)),o&&n.add(e.scrollWrap,o,this.onPointerUp.bind(this))}onPointerDown(t){const s="mousedown"===t.type||"mouse"===t.pointerType;if(s&&t.button>0)return;const{pswp:h}=this;h.opener.isOpen?h.dispatch("pointerDown",{originalEvent:t}).defaultPrevented||(s&&(h.mouseDetected(),this.H(t,"down")),h.animations.stopAll(),this.K(t,"down"),1===this.F&&(this.dragAxis=null,i(this.startP1,this.p1)),this.F>1?(this.W(),this.isMultitouch=!0):this.isMultitouch=!1):t.preventDefault()}onPointerMove(t){this.H(t,"move"),this.F&&(this.K(t,"move"),this.pswp.dispatch("pointerMove",{originalEvent:t}).defaultPrevented||(1!==this.F||this.isDragging?this.F>1&&!this.isZooming&&(this.j(),this.isZooming=!0,this.X(),this.zoomLevels.start(),this.Y(),this.J()):(this.dragAxis||this.tt(),this.dragAxis&&!this.isDragging&&(this.isZooming&&(this.isZooming=!1,this.zoomLevels.end()),this.isDragging=!0,this.W(),this.X(),this.U=Date.now(),this.V=!1,i(this.B,this.p1),this.velocity.x=0,this.velocity.y=0,this.drag.start(),this.Y(),this.J()))))}j(){this.isDragging&&(this.isDragging=!1,this.V||this.it(!0),this.drag.end(),this.dragAxis=null)}onPointerUp(t){this.F&&(this.K(t,"up"),this.pswp.dispatch("pointerUp",{originalEvent:t}).defaultPrevented||(0===this.F&&(this.Y(),this.isDragging?this.j():this.isZooming||this.isMultitouch||this.st(t)),this.F<2&&this.isZooming&&(this.isZooming=!1,this.zoomLevels.end(),1===this.F&&(this.dragAxis=null,this.X()))))}J(){(this.isDragging||this.isZooming)&&(this.it(),this.isDragging?e(this.p1,this.prevP1)||this.drag.change():e(this.p1,this.prevP1)&&e(this.p2,this.prevP2)||this.zoomLevels.change(),this.ht(),this.raf=requestAnimationFrame(this.J.bind(this)))}it(t){const s=Date.now(),h=s-this.U;h<50&&!t||(this.velocity.x=this.et("x",h),this.velocity.y=this.et("y",h),this.U=s,i(this.B,this.p1),this.V=!0)}st(t){const{mainScroll:s}=this.pswp;if(s.isShifted())return void s.moveIndexBy(0,!0);if(t.type.indexOf("cancel")>0)return;if("mouseup"===t.type||"mouse"===t.pointerType)return void this.tapHandler.click(this.startP1,t);const e=this.pswp.options.doubleTapAction?300:0;this.G?(this.W(),h(this.Z,this.startP1)<25&&this.tapHandler.doubleTap(this.startP1,t)):(i(this.Z,this.startP1),this.G=setTimeout((()=>{this.tapHandler.tap(this.startP1,t),this.W()}),e))}W(){this.G&&(clearTimeout(this.G),this.G=null)}et(t,i){const s=this.p1[t]-this.B[t];return Math.abs(s)>1&&i>5?s/i:0}Y(){this.raf&&(cancelAnimationFrame(this.raf),this.raf=null)}H(t,i){this.pswp.applyFilters("preventPointerEvent",!0,t,i)&&t.preventDefault()}K(t,s){if(this.N){const h=t,e=this.O.findIndex((t=>t.id===h.pointerId));"up"===s&&e>-1?this.O.splice(e,1):"down"===s&&-1===e?this.O.push(this.nt(h,{x:0,y:0})):e>-1&&this.nt(h,this.O[e]),this.F=this.O.length,this.F>0&&i(this.p1,this.O[0]),this.F>1&&i(this.p2,this.O[1])}else{const i=t;this.F=0,i.type.indexOf("touch")>-1?i.touches&&i.touches.length>0&&(this.nt(i.touches[0],this.p1),this.F++,i.touches.length>1&&(this.nt(i.touches[1],this.p2),this.F++)):(this.nt(t,this.p1),"up"===s?this.F=0:this.F++)}}ht(){i(this.prevP1,this.p1),i(this.prevP2,this.p2)}X(){i(this.startP1,this.p1),i(this.startP2,this.p2),this.ht()}tt(){if(this.pswp.mainScroll.isShifted())this.dragAxis="x";else{const t=Math.abs(this.p1.x-this.startP1.x)-Math.abs(this.p1.y-this.startP1.y);if(0!==t){const i=t>0?"x":"y";Math.abs(this.p1[i]-this.startP1[i])>=10&&(this.dragAxis=i)}}}nt(t,i){return i.x=t.pageX-this.pswp.offset.x,i.y=t.pageY-this.pswp.offset.y,"pointerId"in t?i.id=t.pointerId:void 0!==t.identifier&&(i.id=t.identifier),i}$(t){this.pswp.mainScroll.isShifted()&&(t.preventDefault(),t.stopPropagation())}}class A{constructor(t){this.pswp=t,this.x=0,this.slideWidth=0,this.ot=0,this.rt=0,this.lt=-1,this.itemHolders=[]}resize(t){const{pswp:i}=this,s=Math.round(i.viewportSize.x+i.viewportSize.x*i.options.spacing),h=s!==this.slideWidth;h&&(this.slideWidth=s,this.moveTo(this.getCurrSlideX())),this.itemHolders.forEach(((i,s)=>{h&&r(i.el,(s+this.lt)*this.slideWidth),t&&i.slide&&i.slide.resize()}))}resetPosition(){this.ot=0,this.rt=0,this.slideWidth=0,this.lt=-1}appendHolders(){this.itemHolders=[];for(let i=0;i<3;i++){const s=t("pswp__item","div",this.pswp.container);s.setAttribute("role","group"),s.setAttribute("aria-roledescription","slide"),s.setAttribute("aria-hidden","true"),s.style.display=1===i?"block":"none",this.itemHolders.push({el:s})}}canBeSwiped(){return this.pswp.getNumItems()>1}moveIndexBy(t,i,s){const{pswp:h}=this;let e=h.potentialIndex+t;const n=h.getNumItems();if(h.canLoop()){e=h.getLoopedIndex(e);const i=(t+n)%n;t=i<=n/2?i:i-n}else e<0?e=0:e>=n&&(e=n-1),t=e-h.potentialIndex;h.potentialIndex=e,this.ot-=t,h.animations.stopMainScroll();const o=this.getCurrSlideX();if(i){h.animations.startSpring({isMainScroll:!0,start:this.x,end:o,velocity:s||0,naturalFrequency:30,dampingRatio:1,onUpdate:t=>{this.moveTo(t)},onComplete:()=>{this.updateCurrItem(),h.appendHeavy()}});let t=h.potentialIndex-h.currIndex;if(h.canLoop()){const i=(t+n)%n;t=i<=n/2?i:i-n}Math.abs(t)>1&&this.updateCurrItem()}else this.moveTo(o),this.updateCurrItem();return Boolean(t)}getCurrSlideX(){return this.slideWidth*this.ot}isShifted(){return this.x!==this.getCurrSlideX()}updateCurrItem(){var t;const{pswp:i}=this,s=this.rt-this.ot;if(!s)return;this.rt=this.ot,i.currIndex=i.potentialIndex;let h,e=Math.abs(s);e>=3&&(this.lt+=s+(s>0?-3:3),e=3,this.itemHolders.forEach((t=>{var i;null===(i=t.slide)||void 0===i||i.destroy(),t.slide=void 0})));for(let t=0;t<e;t++)s>0?(h=this.itemHolders.shift(),h&&(this.itemHolders[2]=h,this.lt++,r(h.el,(this.lt+2)*this.slideWidth),i.setContent(h,i.currIndex-e+t+2))):(h=this.itemHolders.pop(),h&&(this.itemHolders.unshift(h),this.lt--,r(h.el,this.lt*this.slideWidth),i.setContent(h,i.currIndex+e-t-2)));Math.abs(this.lt)>50&&!this.isShifted()&&(this.resetPosition(),this.resize()),i.animations.stopAllPan(),this.itemHolders.forEach(((t,i)=>{t.slide&&t.slide.setIsActive(1===i)})),i.currSlide=null===(t=this.itemHolders[1])||void 0===t?void 0:t.slide,i.contentLoader.updateLazy(s),i.currSlide&&i.currSlide.applyCurrentZoomPan(),i.dispatch("change")}moveTo(t,i){if(!this.pswp.canLoop()&&i){let i=(this.slideWidth*this.ot-t)/this.slideWidth;i+=this.pswp.currIndex;const s=Math.round(t-this.x);(i<0&&s>0||i>=this.pswp.getNumItems()-1&&s<0)&&(t=this.x+.35*s)}this.x=t,this.pswp.container&&r(this.pswp.container,t),this.pswp.dispatch("moveMainScroll",{x:t,dragging:null!=i&&i})}}const D={Escape:27,z:90,ArrowLeft:37,ArrowUp:38,ArrowRight:39,ArrowDown:40,Tab:9},I=(t,i)=>i?t:D[t];class E{constructor(t){this.pswp=t,this.ct=!1,t.on("bindEvents",(()=>{t.options.trapFocus&&(t.options.initialPointerPos||this.dt(),t.events.add(document,"focusin",this.ut.bind(this))),t.events.add(document,"keydown",this.vt.bind(this))}));const i=document.activeElement;t.on("destroy",(()=>{t.options.returnFocus&&i&&this.ct&&i.focus()}))}dt(){!this.ct&&this.pswp.element&&(this.pswp.element.focus(),this.ct=!0)}vt(t){const{pswp:i}=this;if(i.dispatch("keydown",{originalEvent:t}).defaultPrevented)return;if(function(t){return"button"in t&&1===t.button||t.ctrlKey||t.metaKey||t.altKey||t.shiftKey}(t))return;let s,h,e=!1;const n="key"in t;switch(n?t.key:t.keyCode){case I("Escape",n):i.options.escKey&&(s="close");break;case I("z",n):s="toggleZoom";break;case I("ArrowLeft",n):h="x";break;case I("ArrowUp",n):h="y";break;case I("ArrowRight",n):h="x",e=!0;break;case I("ArrowDown",n):e=!0,h="y";break;case I("Tab",n):this.dt()}if(h){t.preventDefault();const{currSlide:n}=i;i.options.arrowKeys&&"x"===h&&i.getNumItems()>1?s=e?"next":"prev":n&&n.currZoomLevel>n.zoomLevels.fit&&(n.pan[h]+=e?-80:80,n.panTo(n.pan.x,n.pan.y))}s&&(t.preventDefault(),i[s]())}ut(t){const{template:i}=this.pswp;i&&document!==t.target&&i!==t.target&&!i.contains(t.target)&&i.focus()}}const L="cubic-bezier(.4,0,.22,1)";class k{constructor(t){var i;this.props=t;const{target:s,onComplete:h,transform:e,onFinish:n=(()=>{}),duration:o=333,easing:r=L}=t;this.onFinish=n;const l=e?"transform":"opacity",c=null!==(i=t[l])&&void 0!==i?i:"";this.ft=s,this.wt=h,this.gt=!1,this.yt=this.yt.bind(this),this._t=setTimeout((()=>{a(s,l,o,r),this._t=setTimeout((()=>{s.addEventListener("transitionend",this.yt,!1),s.addEventListener("transitioncancel",this.yt,!1),this._t=setTimeout((()=>{this.xt()}),o+500),s.style[l]=c}),30)}),0)}yt(t){t.target===this.ft&&this.xt()}xt(){this.gt||(this.gt=!0,this.onFinish(),this.wt&&this.wt())}destroy(){this._t&&clearTimeout(this._t),a(this.ft),this.ft.removeEventListener("transitionend",this.yt,!1),this.ft.removeEventListener("transitioncancel",this.yt,!1),this.gt||this.xt()}}class Z{constructor(t,i,s){this.velocity=1e3*t,this.bt=i||.75,this.St=s||12,this.zt=this.St,this.bt<1&&(this.zt*=Math.sqrt(1-this.bt*this.bt))}easeFrame(t,i){let s,h=0;i/=1e3;const e=Math.E**(-this.bt*this.St*i);if(1===this.bt)s=this.velocity+this.St*t,h=(t+s*i)*e,this.velocity=h*-this.St+s*e;else if(this.bt<1){s=1/this.zt*(this.bt*this.St*t+this.velocity);const n=Math.cos(this.zt*i),o=Math.sin(this.zt*i);h=e*(t*n+s*o),this.velocity=h*-this.St*this.bt+e*(-this.zt*t*o+this.zt*s*n)}return h}}class B{constructor(t){this.props=t,this.Mt=0;const{start:i,end:s,velocity:h,onUpdate:e,onComplete:n,onFinish:o=(()=>{}),dampingRatio:r,naturalFrequency:a}=t;this.onFinish=o;const l=new Z(h,r,a);let c=Date.now(),d=i-s;const u=()=>{this.Mt&&(d=l.easeFrame(d,Date.now()-c),Math.abs(d)<1&&Math.abs(l.velocity)<50?(e(s),n&&n(),this.onFinish()):(c=Date.now(),e(d+s),this.Mt=requestAnimationFrame(u)))};this.Mt=requestAnimationFrame(u)}destroy(){this.Mt>=0&&cancelAnimationFrame(this.Mt),this.Mt=0}}class F{constructor(){this.activeAnimations=[]}startSpring(t){this.Pt(t,!0)}startTransition(t){this.Pt(t)}Pt(t,i){const s=i?new B(t):new k(t);return this.activeAnimations.push(s),s.onFinish=()=>this.stop(s),s}stop(t){t.destroy();const i=this.activeAnimations.indexOf(t);i>-1&&this.activeAnimations.splice(i,1)}stopAll(){this.activeAnimations.forEach((t=>{t.destroy()})),this.activeAnimations=[]}stopAllPan(){this.activeAnimations=this.activeAnimations.filter((t=>!t.props.isPan||(t.destroy(),!1)))}stopMainScroll(){this.activeAnimations=this.activeAnimations.filter((t=>!t.props.isMainScroll||(t.destroy(),!1)))}isPanRunning(){return this.activeAnimations.some((t=>t.props.isPan))}}class O{constructor(t){this.pswp=t,t.events.add(t.element,"wheel",this.Ct.bind(this))}Ct(t){t.preventDefault();const{currSlide:i}=this.pswp;let{deltaX:s,deltaY:h}=t;if(i&&!this.pswp.dispatch("wheel",{originalEvent:t}).defaultPrevented)if(t.ctrlKey||this.pswp.options.wheelToZoom){if(i.isZoomable()){let s=-h;1===t.deltaMode?s*=.05:s*=t.deltaMode?1:.002,s=2**s;const e=i.currZoomLevel*s;i.zoomTo(e,{x:t.clientX,y:t.clientY})}}else i.isPannable()&&(1===t.deltaMode&&(s*=18,h*=18),i.panTo(i.pan.x-s,i.pan.y-h))}}class R{constructor(i,s){var h;const e=s.name||s.className;let n=s.html;if(!1===i.options[e])return;"string"==typeof i.options[e+"SVG"]&&(n=i.options[e+"SVG"]),i.dispatch("uiElementCreate",{data:s});let o="";s.isButton?(o+="pswp__button ",o+=s.className||`pswp__button--${s.name}`):o+=s.className||`pswp__${s.name}`;let r=s.isButton?s.tagName||"button":s.tagName||"div";r=r.toLowerCase();const a=t(o,r);if(s.isButton){"button"===r&&(a.type="button");let{title:t}=s;const{ariaLabel:h}=s;"string"==typeof i.options[e+"Title"]&&(t=i.options[e+"Title"]),t&&(a.title=t);const n=h||t;n&&a.setAttribute("aria-label",n)}a.innerHTML=function(t){if("string"==typeof t)return t;if(!t||!t.isCustomSVG)return"";const i=t;let s='<svg aria-hidden="true" class="pswp__icn" viewBox="0 0 %d %d" width="%d" height="%d">';return s=s.split("%d").join(i.size||32),i.outlineID&&(s+='<use class="pswp__icn-shadow" xlink:href="#'+i.outlineID+'"/>'),s+=i.inner,s+="</svg>",s}(n),s.onInit&&s.onInit(a,i),s.onClick&&(a.onclick=t=>{"string"==typeof s.onClick?i[s.onClick]():"function"==typeof s.onClick&&s.onClick(t,a,i)});const l=s.appendTo||"bar";let c=i.element;"bar"===l?(i.topBar||(i.topBar=t("pswp__top-bar pswp__hide-on-close","div",i.scrollWrap)),c=i.topBar):(a.classList.add("pswp__hide-on-close"),"wrapper"===l&&(c=i.scrollWrap)),null===(h=c)||void 0===h||h.appendChild(i.applyFilters("uiElement",a,s))}}function N(t,i,s){t.classList.add("pswp__button--arrow"),t.setAttribute("aria-controls","pswp__items"),i.on("change",(()=>{i.options.loop||(t.disabled=s?!(i.currIndex<i.getNumItems()-1):!(i.currIndex>0))}))}const U={name:"arrowPrev",className:"pswp__button--arrow--prev",title:"Previous",order:10,isButton:!0,appendTo:"wrapper",html:{isCustomSVG:!0,size:60,inner:'<path d="M29 43l-3 3-16-16 16-16 3 3-13 13 13 13z" id="pswp__icn-arrow"/>',outlineID:"pswp__icn-arrow"},onClick:"prev",onInit:N},V={name:"arrowNext",className:"pswp__button--arrow--next",title:"Next",order:11,isButton:!0,appendTo:"wrapper",html:{isCustomSVG:!0,size:60,inner:'<use xlink:href="#pswp__icn-arrow"/>',outlineID:"pswp__icn-arrow"},onClick:"next",onInit:(t,i)=>{N(t,i,!0)}},G={name:"close",title:"Close",order:20,isButton:!0,html:{isCustomSVG:!0,inner:'<path d="M24 10l-2-2-6 6-6-6-2 2 6 6-6 6 2 2 6-6 6 6 2-2-6-6z" id="pswp__icn-close"/>',outlineID:"pswp__icn-close"},onClick:"close"},$={name:"zoom",title:"Zoom",order:10,isButton:!0,html:{isCustomSVG:!0,inner:'<path d="M17.426 19.926a6 6 0 1 1 1.5-1.5L23 22.5 21.5 24l-4.074-4.074z" id="pswp__icn-zoom"/><path fill="currentColor" class="pswp__zoom-icn-bar-h" d="M11 16v-2h6v2z"/><path fill="currentColor" class="pswp__zoom-icn-bar-v" d="M13 12h2v6h-2z"/>',outlineID:"pswp__icn-zoom"},onClick:"toggleZoom"},q={name:"preloader",appendTo:"bar",order:7,html:{isCustomSVG:!0,inner:'<path fill-rule="evenodd" clip-rule="evenodd" d="M21.2 16a5.2 5.2 0 1 1-5.2-5.2V8a8 8 0 1 0 8 8h-2.8Z" id="pswp__icn-loading"/>',outlineID:"pswp__icn-loading"},onInit:(t,i)=>{let s,h=null;const e=i=>{var h,e;s!==i&&(s=i,h="active",e=i,t.classList.toggle("pswp__preloader--"+h,e))},n=()=>{var t;if(null===(t=i.currSlide)||void 0===t||!t.content.isLoading())return e(!1),void(h&&(clearTimeout(h),h=null));h||(h=setTimeout((()=>{var t;e(Boolean(null===(t=i.currSlide)||void 0===t?void 0:t.content.isLoading())),h=null}),i.options.preloaderDelay))};i.on("change",n),i.on("loadComplete",(t=>{i.currSlide===t.slide&&n()})),i.ui&&(i.ui.updatePreloaderVisibility=n)}},H={name:"counter",order:5,onInit:(t,i)=>{i.on("change",(()=>{t.innerText=i.currIndex+1+i.options.indexIndicatorSep+i.getNumItems()}))}};function K(t,i){t.classList.toggle("pswp--zoomed-in",i)}class W{constructor(t){this.pswp=t,this.isRegistered=!1,this.uiElementsData=[],this.items=[],this.updatePreloaderVisibility=()=>{},this.Tt=void 0}init(){const{pswp:t}=this;this.isRegistered=!1,this.uiElementsData=[G,U,V,$,q,H],t.dispatch("uiRegister"),this.uiElementsData.sort(((t,i)=>(t.order||0)-(i.order||0))),this.items=[],this.isRegistered=!0,this.uiElementsData.forEach((t=>{this.registerElement(t)})),t.on("change",(()=>{var i;null===(i=t.element)||void 0===i||i.classList.toggle("pswp--one-slide",1===t.getNumItems())})),t.on("zoomPanUpdate",(()=>this.At()))}registerElement(t){this.isRegistered?this.items.push(new R(this.pswp,t)):this.uiElementsData.push(t)}At(){const{template:t,currSlide:i,options:s}=this.pswp;if(this.pswp.opener.isClosing||!t||!i)return;let{currZoomLevel:h}=i;if(this.pswp.opener.isOpen||(h=i.zoomLevels.initial),h===this.Tt)return;this.Tt=h;const e=i.zoomLevels.initial-i.zoomLevels.secondary;if(Math.abs(e)<.01||!i.isZoomable())return K(t,!1),void t.classList.remove("pswp--zoom-allowed");t.classList.add("pswp--zoom-allowed");K(t,(h===i.zoomLevels.initial?i.zoomLevels.secondary:i.zoomLevels.initial)<=h),"zoom"!==s.imageClickAction&&"zoom-or-close"!==s.imageClickAction||t.classList.add("pswp--click-to-zoom")}}class j{constructor(t,i){this.type=t,this.defaultPrevented=!1,i&&Object.assign(this,i)}preventDefault(){this.defaultPrevented=!0}}class X{constructor(i,s){if(this.element=t("pswp__img pswp__img--placeholder",i?"img":"div",s),i){const t=this.element;t.decoding="async",t.alt="",t.src=i,t.setAttribute("role","presentation")}this.element.setAttribute("aria-hidden","true")}setDisplayedSize(t,i){this.element&&("IMG"===this.element.tagName?(l(this.element,250,"auto"),this.element.style.transformOrigin="0 0",this.element.style.transform=o(0,0,t/250)):l(this.element,t,i))}destroy(){var t;null!==(t=this.element)&&void 0!==t&&t.parentNode&&this.element.remove(),this.element=null}}class Y{constructor(t,i,s){this.instance=i,this.data=t,this.index=s,this.element=void 0,this.placeholder=void 0,this.slide=void 0,this.displayedImageWidth=0,this.displayedImageHeight=0,this.width=Number(this.data.w)||Number(this.data.width)||0,this.height=Number(this.data.h)||Number(this.data.height)||0,this.isAttached=!1,this.hasSlide=!1,this.isDecoding=!1,this.state=c,this.data.type?this.type=this.data.type:this.data.src?this.type="image":this.type="html",this.instance.dispatch("contentInit",{content:this})}removePlaceholder(){this.placeholder&&!this.keepPlaceholder()&&setTimeout((()=>{this.placeholder&&(this.placeholder.destroy(),this.placeholder=void 0)}),1e3)}load(i,s){if(this.slide&&this.usePlaceholder())if(this.placeholder){const t=this.placeholder.element;t&&!t.parentElement&&this.slide.container.prepend(t)}else{const t=this.instance.applyFilters("placeholderSrc",!(!this.data.msrc||!this.slide.isFirstSlide)&&this.data.msrc,this);this.placeholder=new X(t,this.slide.container)}this.element&&!s||this.instance.dispatch("contentLoad",{content:this,isLazy:i}).defaultPrevented||(this.isImageContent()?(this.element=t("pswp__img","img"),this.displayedImageWidth&&this.loadImage(i)):(this.element=t("pswp__content","div"),this.element.innerHTML=this.data.html||""),s&&this.slide&&this.slide.updateContentSize(!0))}loadImage(t){var i,s;if(!this.isImageContent()||!this.element||this.instance.dispatch("contentLoadImage",{content:this,isLazy:t}).defaultPrevented)return;const h=this.element;this.updateSrcsetSizes(),this.data.srcset&&(h.srcset=this.data.srcset),h.src=null!==(i=this.data.src)&&void 0!==i?i:"",h.alt=null!==(s=this.data.alt)&&void 0!==s?s:"",this.state=d,h.complete?this.onLoaded():(h.onload=()=>{this.onLoaded()},h.onerror=()=>{this.onError()})}setSlide(t){this.slide=t,this.hasSlide=!0,this.instance=t.pswp}onLoaded(){this.state=u,this.slide&&this.element&&(this.instance.dispatch("loadComplete",{slide:this.slide,content:this}),this.slide.isActive&&this.slide.heavyAppended&&!this.element.parentNode&&(this.append(),this.slide.updateContentSize(!0)),this.state!==u&&this.state!==p||this.removePlaceholder())}onError(){this.state=p,this.slide&&(this.displayError(),this.instance.dispatch("loadComplete",{slide:this.slide,isError:!0,content:this}),this.instance.dispatch("loadError",{slide:this.slide,content:this}))}isLoading(){return this.instance.applyFilters("isContentLoading",this.state===d,this)}isError(){return this.state===p}isImageContent(){return"image"===this.type}setDisplayedSize(t,i){if(this.element&&(this.placeholder&&this.placeholder.setDisplayedSize(t,i),!this.instance.dispatch("contentResize",{content:this,width:t,height:i}).defaultPrevented&&(l(this.element,t,i),this.isImageContent()&&!this.isError()))){const s=!this.displayedImageWidth&&t;this.displayedImageWidth=t,this.displayedImageHeight=i,s?this.loadImage(!1):this.updateSrcsetSizes(),this.slide&&this.instance.dispatch("imageSizeChange",{slide:this.slide,width:t,height:i,content:this})}}isZoomable(){return this.instance.applyFilters("isContentZoomable",this.isImageContent()&&this.state!==p,this)}updateSrcsetSizes(){if(!this.isImageContent()||!this.element||!this.data.srcset)return;const t=this.element,i=this.instance.applyFilters("srcsetSizesWidth",this.displayedImageWidth,this);(!t.dataset.largestUsedSize||i>parseInt(t.dataset.largestUsedSize,10))&&(t.sizes=i+"px",t.dataset.largestUsedSize=String(i))}usePlaceholder(){return this.instance.applyFilters("useContentPlaceholder",this.isImageContent(),this)}lazyLoad(){this.instance.dispatch("contentLazyLoad",{content:this}).defaultPrevented||this.load(!0)}keepPlaceholder(){return this.instance.applyFilters("isKeepingPlaceholder",this.isLoading(),this)}destroy(){this.hasSlide=!1,this.slide=void 0,this.instance.dispatch("contentDestroy",{content:this}).defaultPrevented||(this.remove(),this.placeholder&&(this.placeholder.destroy(),this.placeholder=void 0),this.isImageContent()&&this.element&&(this.element.onload=null,this.element.onerror=null,this.element=void 0))}displayError(){if(this.slide){var i,s;let h=t("pswp__error-msg","div");h.innerText=null!==(i=null===(s=this.instance.options)||void 0===s?void 0:s.errorMsg)&&void 0!==i?i:"",h=this.instance.applyFilters("contentErrorElement",h,this),this.element=t("pswp__content pswp__error-msg-container","div"),this.element.appendChild(h),this.slide.container.innerText="",this.slide.container.appendChild(this.element),this.slide.updateContentSize(!0),this.removePlaceholder()}}append(){if(this.isAttached||!this.element)return;if(this.isAttached=!0,this.state===p)return void this.displayError();if(this.instance.dispatch("contentAppend",{content:this}).defaultPrevented)return;const t="decode"in this.element;this.isImageContent()?t&&this.slide&&(!this.slide.isActive||m())?(this.isDecoding=!0,this.element.decode().catch((()=>{})).finally((()=>{this.isDecoding=!1,this.appendImage()}))):this.appendImage():this.slide&&!this.element.parentNode&&this.slide.container.appendChild(this.element)}activate(){!this.instance.dispatch("contentActivate",{content:this}).defaultPrevented&&this.slide&&(this.isImageContent()&&this.isDecoding&&!m()?this.appendImage():this.isError()&&this.load(!1,!0),this.slide.holderElement&&this.slide.holderElement.setAttribute("aria-hidden","false"))}deactivate(){this.instance.dispatch("contentDeactivate",{content:this}),this.slide&&this.slide.holderElement&&this.slide.holderElement.setAttribute("aria-hidden","true")}remove(){this.isAttached=!1,this.instance.dispatch("contentRemove",{content:this}).defaultPrevented||(this.element&&this.element.parentNode&&this.element.remove(),this.placeholder&&this.placeholder.element&&this.placeholder.element.remove())}appendImage(){this.isAttached&&(this.instance.dispatch("contentAppendImage",{content:this}).defaultPrevented||(this.slide&&this.element&&!this.element.parentNode&&this.slide.container.appendChild(this.element),this.state!==u&&this.state!==p||this.removePlaceholder()))}}function J(t,i,s){const h=i.createContentFromData(t,s);let e;const{options:n}=i;if(n){let o;e=new x(n,t,-1),o=i.pswp?i.pswp.viewportSize:w(n,i);const r=y(n,o,t,s);e.update(h.width,h.height,r)}return h.lazyLoad(),e&&h.setDisplayedSize(Math.ceil(h.width*e.initial),Math.ceil(h.height*e.initial)),h}class Q{constructor(t){this.pswp=t,this.limit=Math.max(t.options.preload[0]+t.options.preload[1]+1,5),this.Dt=[]}updateLazy(t){const{pswp:i}=this;if(i.dispatch("lazyLoad").defaultPrevented)return;const{preload:s}=i.options,h=void 0===t||t>=0;let e;for(e=0;e<=s[1];e++)this.loadSlideByIndex(i.currIndex+(h?e:-e));for(e=1;e<=s[0];e++)this.loadSlideByIndex(i.currIndex+(h?-e:e))}loadSlideByIndex(t){const i=this.pswp.getLoopedIndex(t);let s=this.getContentByIndex(i);s||(s=function(t,i){const s=i.getItemData(t);if(!i.dispatch("lazyLoadSlide",{index:t,itemData:s}).defaultPrevented)return J(s,i,t)}(i,this.pswp),s&&this.addToCache(s))}getContentBySlide(t){let i=this.getContentByIndex(t.index);return i||(i=this.pswp.createContentFromData(t.data,t.index),this.addToCache(i)),i.setSlide(t),i}addToCache(t){if(this.removeByIndex(t.index),this.Dt.push(t),this.Dt.length>this.limit){const t=this.Dt.findIndex((t=>!t.isAttached&&!t.hasSlide));if(-1!==t){this.Dt.splice(t,1)[0].destroy()}}}removeByIndex(t){const i=this.Dt.findIndex((i=>i.index===t));-1!==i&&this.Dt.splice(i,1)}getContentByIndex(t){return this.Dt.find((i=>i.index===t))}destroy(){this.Dt.forEach((t=>t.destroy())),this.Dt=[]}}const tt=.003;class it{constructor(t){this.pswp=t,this.isClosed=!0,this.isOpen=!1,this.isClosing=!1,this.isOpening=!1,this.It=void 0,this.Et=!1,this.Lt=!1,this.kt=!1,this.Zt=!1,this.Bt=void 0,this.Ft=void 0,this.Ot=void 0,this.Rt=void 0,this.Nt=void 0,this.Ut=this.Ut.bind(this),t.on("firstZoomPan",this.Ut)}open(){this.Ut(),this.Pt()}close(){if(this.isClosed||this.isClosing||this.isOpening)return;const t=this.pswp.currSlide;this.isOpen=!1,this.isOpening=!1,this.isClosing=!0,this.It=this.pswp.options.hideAnimationDuration,t&&t.currZoomLevel*t.width>=this.pswp.options.maxWidthToAnimate&&(this.It=0),this.Vt(),setTimeout((()=>{this.Pt()}),this.Lt?30:0)}Ut(){if(this.pswp.off("firstZoomPan",this.Ut),!this.isOpening){const t=this.pswp.currSlide;this.isOpening=!0,this.isClosing=!1,this.It=this.pswp.options.showAnimationDuration,t&&t.zoomLevels.initial*t.width>=this.pswp.options.maxWidthToAnimate&&(this.It=0),this.Vt()}}Vt(){const{pswp:t}=this,i=this.pswp.currSlide,{options:s}=t;var h,e;("fade"===s.showHideAnimationType?(s.showHideOpacity=!0,this.Nt=void 0):"none"===s.showHideAnimationType?(s.showHideOpacity=!1,this.It=0,this.Nt=void 0):this.isOpening&&t.Gt?this.Nt=t.Gt:this.Nt=this.pswp.getThumbBounds(),this.Bt=null==i?void 0:i.getPlaceholderElement(),t.animations.stopAll(),this.Et=Boolean(this.It&&this.It>50),this.$t=Boolean(this.Nt)&&(null==i?void 0:i.content.usePlaceholder())&&(!this.isClosing||!t.mainScroll.isShifted()),this.$t)?this.kt=null!==(h=s.showHideOpacity)&&void 0!==h&&h:(this.kt=!0,this.isOpening&&i&&(i.zoomAndPanToInitial(),i.applyCurrentZoomPan()));if(this.Zt=!this.kt&&this.pswp.options.bgOpacity>tt,this.Ft=this.kt?t.element:t.bg,!this.Et)return this.It=0,this.$t=!1,this.Zt=!1,this.kt=!0,void(this.isOpening&&(t.element&&(t.element.style.opacity=String(tt)),t.applyBgOpacity(1)));this.$t&&this.Nt&&this.Nt.innerRect?(this.Lt=!0,this.Ot=this.pswp.container,this.Rt=null===(e=this.pswp.currSlide)||void 0===e?void 0:e.holderElement,t.container&&(t.container.style.overflow="hidden",t.container.style.width=t.viewportSize.x+"px")):this.Lt=!1;this.isOpening?(this.kt?(t.element&&(t.element.style.opacity=String(tt)),t.applyBgOpacity(1)):(this.Zt&&t.bg&&(t.bg.style.opacity=String(tt)),t.element&&(t.element.style.opacity="1")),this.$t&&(this.qt(),this.Bt&&(this.Bt.style.willChange="transform",this.Bt.style.opacity=String(tt)))):this.isClosing&&(t.mainScroll.itemHolders[0]&&(t.mainScroll.itemHolders[0].el.style.display="none"),t.mainScroll.itemHolders[2]&&(t.mainScroll.itemHolders[2].el.style.display="none"),this.Lt&&0!==t.mainScroll.x&&(t.mainScroll.resetPosition(),t.mainScroll.resize()))}Pt(){this.isOpening&&this.Et&&this.Bt&&"IMG"===this.Bt.tagName?new Promise((t=>{let i=!1,s=!0;var h;(h=this.Bt,"decode"in h?h.decode().catch((()=>{})):h.complete?Promise.resolve(h):new Promise(((t,i)=>{h.onload=()=>t(h),h.onerror=i}))).finally((()=>{i=!0,s||t(!0)})),setTimeout((()=>{s=!1,i&&t(!0)}),50),setTimeout(t,250)})).finally((()=>this.Ht())):this.Ht()}Ht(){var t,i;null===(t=this.pswp.element)||void 0===t||t.style.setProperty("--pswp-transition-duration",this.It+"ms"),this.pswp.dispatch(this.isOpening?"openingAnimationStart":"closingAnimationStart"),this.pswp.dispatch("initialZoom"+(this.isOpening?"In":"Out")),null===(i=this.pswp.element)||void 0===i||i.classList.toggle("pswp--ui-visible",this.isOpening),this.isOpening?(this.Bt&&(this.Bt.style.opacity="1"),this.Kt()):this.isClosing&&this.Wt(),this.Et||this.jt()}jt(){const{pswp:t}=this;if(this.isOpen=this.isOpening,this.isClosed=this.isClosing,this.isOpening=!1,this.isClosing=!1,t.dispatch(this.isOpen?"openingAnimationEnd":"closingAnimationEnd"),t.dispatch("initialZoom"+(this.isOpen?"InEnd":"OutEnd")),this.isClosed)t.destroy();else if(this.isOpen){var i;this.$t&&t.container&&(t.container.style.overflow="visible",t.container.style.width="100%"),null===(i=t.currSlide)||void 0===i||i.applyCurrentZoomPan()}}Kt(){const{pswp:t}=this;this.$t&&(this.Lt&&this.Ot&&this.Rt&&(this.Xt(this.Ot,"transform","translate3d(0,0,0)"),this.Xt(this.Rt,"transform","none")),t.currSlide&&(t.currSlide.zoomAndPanToInitial(),this.Xt(t.currSlide.container,"transform",t.currSlide.getCurrentTransform()))),this.Zt&&t.bg&&this.Xt(t.bg,"opacity",String(t.options.bgOpacity)),this.kt&&t.element&&this.Xt(t.element,"opacity","1")}Wt(){const{pswp:t}=this;this.$t&&this.qt(!0),this.Zt&&t.bgOpacity>.01&&t.bg&&this.Xt(t.bg,"opacity","0"),this.kt&&t.element&&this.Xt(t.element,"opacity","0")}qt(t){if(!this.Nt)return;const{pswp:s}=this,{innerRect:h}=this.Nt,{currSlide:e,viewportSize:n}=s;if(this.Lt&&h&&this.Ot&&this.Rt){const i=-n.x+(this.Nt.x-h.x)+h.w,s=-n.y+(this.Nt.y-h.y)+h.h,e=n.x-h.w,a=n.y-h.h;t?(this.Xt(this.Ot,"transform",o(i,s)),this.Xt(this.Rt,"transform",o(e,a))):(r(this.Ot,i,s),r(this.Rt,e,a))}e&&(i(e.pan,h||this.Nt),e.currZoomLevel=this.Nt.w/e.width,t?this.Xt(e.container,"transform",e.getCurrentTransform()):e.applyCurrentZoomPan())}Xt(t,i,s){if(!this.It)return void(t.style[i]=s);const{animations:h}=this.pswp,e={duration:this.It,easing:this.pswp.options.easing,onComplete:()=>{h.activeAnimations.length||this.jt()},target:t};e[i]=s,h.startTransition(e)}}const st={allowPanToNext:!0,spacing:.1,loop:!0,pinchToClose:!0,closeOnVerticalDrag:!0,hideAnimationDuration:333,showAnimationDuration:333,zoomAnimationDuration:333,escKey:!0,arrowKeys:!0,trapFocus:!0,returnFocus:!0,maxWidthToAnimate:4e3,clickToCloseNonZoomable:!0,imageClickAction:"zoom-or-close",bgClickAction:"close",tapAction:"toggle-controls",doubleTapAction:"zoom",indexIndicatorSep:" / ",preloaderDelay:2e3,bgOpacity:.8,index:0,errorMsg:"The image cannot be loaded",preload:[1,2],easing:"cubic-bezier(.4,0,.22,1)"};return class extends class extends class{constructor(){this.Yt={},this.Jt={},this.pswp=void 0,this.options=void 0}addFilter(t,i,s=100){var h,e,n;this.Jt[t]||(this.Jt[t]=[]),null===(h=this.Jt[t])||void 0===h||h.push({fn:i,priority:s}),null===(e=this.Jt[t])||void 0===e||e.sort(((t,i)=>t.priority-i.priority)),null===(n=this.pswp)||void 0===n||n.addFilter(t,i,s)}removeFilter(t,i){this.Jt[t]&&(this.Jt[t]=this.Jt[t].filter((t=>t.fn!==i))),this.pswp&&this.pswp.removeFilter(t,i)}applyFilters(t,...i){var s;return null===(s=this.Jt[t])||void 0===s||s.forEach((t=>{i[0]=t.fn.apply(this,i)})),i[0]}on(t,i){var s,h;this.Yt[t]||(this.Yt[t]=[]),null===(s=this.Yt[t])||void 0===s||s.push(i),null===(h=this.pswp)||void 0===h||h.on(t,i)}off(t,i){var s;this.Yt[t]&&(this.Yt[t]=this.Yt[t].filter((t=>i!==t))),null===(s=this.pswp)||void 0===s||s.off(t,i)}dispatch(t,i){var s;if(this.pswp)return this.pswp.dispatch(t,i);const h=new j(t,i);return null===(s=this.Yt[t])||void 0===s||s.forEach((t=>{t.call(this,h)})),h}}{getNumItems(){var t;let i=0;const s=null===(t=this.options)||void 0===t?void 0:t.dataSource;s&&"length"in s?i=s.length:s&&"gallery"in s&&(s.items||(s.items=this.Qt(s.gallery)),s.items&&(i=s.items.length));const h=this.dispatch("numItems",{dataSource:s,numItems:i});return this.applyFilters("numItems",h.numItems,s)}createContentFromData(t,i){return new Y(t,this,i)}getItemData(t){var i;const s=null===(i=this.options)||void 0===i?void 0:i.dataSource;let h={};Array.isArray(s)?h=s[t]:s&&"gallery"in s&&(s.items||(s.items=this.Qt(s.gallery)),h=s.items[t]);let e=h;e instanceof Element&&(e=this.ti(e));const n=this.dispatch("itemData",{itemData:e||{},index:t});return this.applyFilters("itemData",n.itemData,t)}Qt(t){var i,s;return null!==(i=this.options)&&void 0!==i&&i.children||null!==(s=this.options)&&void 0!==s&&s.childSelector?function(t,i,s=document){let h=[];if(t instanceof Element)h=[t];else if(t instanceof NodeList||Array.isArray(t))h=Array.from(t);else{const e="string"==typeof t?t:i;e&&(h=Array.from(s.querySelectorAll(e)))}return h}(this.options.children,this.options.childSelector,t)||[]:[t]}ti(t){const i={element:t},s="A"===t.tagName?t:t.querySelector("a");if(s){i.src=s.dataset.pswpSrc||s.href,s.dataset.pswpSrcset&&(i.srcset=s.dataset.pswpSrcset),i.width=s.dataset.pswpWidth?parseInt(s.dataset.pswpWidth,10):0,i.height=s.dataset.pswpHeight?parseInt(s.dataset.pswpHeight,10):0,i.w=i.width,i.h=i.height,s.dataset.pswpType&&(i.type=s.dataset.pswpType);const e=t.querySelector("img");var h;if(e)i.msrc=e.currentSrc||e.src,i.alt=null!==(h=e.getAttribute("alt"))&&void 0!==h?h:"";(s.dataset.pswpCropped||s.dataset.cropped)&&(i.thumbCropped=!0)}return this.applyFilters("domItemData",i,t,s)}lazyLoadData(t,i){return J(t,this,i)}}{constructor(t){super(),this.options=this.ii(t||{}),this.offset={x:0,y:0},this.si={x:0,y:0},this.viewportSize={x:0,y:0},this.bgOpacity=1,this.currIndex=0,this.potentialIndex=0,this.isOpen=!1,this.isDestroying=!1,this.hasMouse=!1,this.hi={},this.Gt=void 0,this.topBar=void 0,this.element=void 0,this.template=void 0,this.container=void 0,this.scrollWrap=void 0,this.currSlide=void 0,this.events=new f,this.animations=new F,this.mainScroll=new A(this),this.gestures=new T(this),this.opener=new it(this),this.keyboard=new E(this),this.contentLoader=new Q(this)}init(){if(this.isOpen||this.isDestroying)return!1;this.isOpen=!0,this.dispatch("init"),this.dispatch("beforeOpen"),this.ei();let t="pswp--open";return this.gestures.supportsTouch&&(t+=" pswp--touch"),this.options.mainClass&&(t+=" "+this.options.mainClass),this.element&&(this.element.className+=" "+t),this.currIndex=this.options.index||0,this.potentialIndex=this.currIndex,this.dispatch("firstUpdate"),this.scrollWheel=new O(this),(Number.isNaN(this.currIndex)||this.currIndex<0||this.currIndex>=this.getNumItems())&&(this.currIndex=0),this.gestures.supportsTouch||this.mouseDetected(),this.updateSize(),this.offset.y=window.pageYOffset,this.hi=this.getItemData(this.currIndex),this.dispatch("gettingData",{index:this.currIndex,data:this.hi,slide:void 0}),this.Gt=this.getThumbBounds(),this.dispatch("initialLayout"),this.on("openingAnimationEnd",(()=>{const{itemHolders:t}=this.mainScroll;t[0]&&(t[0].el.style.display="block",this.setContent(t[0],this.currIndex-1)),t[2]&&(t[2].el.style.display="block",this.setContent(t[2],this.currIndex+1)),this.appendHeavy(),this.contentLoader.updateLazy(),this.events.add(window,"resize",this.ni.bind(this)),this.events.add(window,"scroll",this.oi.bind(this)),this.dispatch("bindEvents")})),this.mainScroll.itemHolders[1]&&this.setContent(this.mainScroll.itemHolders[1],this.currIndex),this.dispatch("change"),this.opener.open(),this.dispatch("afterInit"),!0}getLoopedIndex(t){const i=this.getNumItems();return this.options.loop&&(t>i-1&&(t-=i),t<0&&(t+=i)),n(t,0,i-1)}appendHeavy(){this.mainScroll.itemHolders.forEach((t=>{var i;null===(i=t.slide)||void 0===i||i.appendHeavy()}))}goTo(t){this.mainScroll.moveIndexBy(this.getLoopedIndex(t)-this.potentialIndex)}next(){this.goTo(this.potentialIndex+1)}prev(){this.goTo(this.potentialIndex-1)}zoomTo(...t){var i;null===(i=this.currSlide)||void 0===i||i.zoomTo(...t)}toggleZoom(){var t;null===(t=this.currSlide)||void 0===t||t.toggleZoom()}close(){this.opener.isOpen&&!this.isDestroying&&(this.isDestroying=!0,this.dispatch("close"),this.events.removeAll(),this.opener.close())}destroy(){var t;if(!this.isDestroying)return this.options.showHideAnimationType="none",void this.close();this.dispatch("destroy"),this.Yt={},this.scrollWrap&&(this.scrollWrap.ontouchmove=null,this.scrollWrap.ontouchend=null),null===(t=this.element)||void 0===t||t.remove(),this.mainScroll.itemHolders.forEach((t=>{var i;null===(i=t.slide)||void 0===i||i.destroy()})),this.contentLoader.destroy(),this.events.removeAll()}refreshSlideContent(t){this.contentLoader.removeByIndex(t),this.mainScroll.itemHolders.forEach(((i,s)=>{var h,e;let n=(null!==(h=null===(e=this.currSlide)||void 0===e?void 0:e.index)&&void 0!==h?h:0)-1+s;var o;(this.canLoop()&&(n=this.getLoopedIndex(n)),n===t)&&(this.setContent(i,t,!0),1===s&&(this.currSlide=i.slide,null===(o=i.slide)||void 0===o||o.setIsActive(!0)))})),this.dispatch("change")}setContent(t,i,s){if(this.canLoop()&&(i=this.getLoopedIndex(i)),t.slide){if(t.slide.index===i&&!s)return;t.slide.destroy(),t.slide=void 0}if(!this.canLoop()&&(i<0||i>=this.getNumItems()))return;const h=this.getItemData(i);t.slide=new b(h,i,this),i===this.currIndex&&(this.currSlide=t.slide),t.slide.append(t.el)}getViewportCenterPoint(){return{x:this.viewportSize.x/2,y:this.viewportSize.y/2}}updateSize(t){if(this.isDestroying)return;const s=w(this.options,this);!t&&e(s,this.si)||(i(this.si,s),this.dispatch("beforeResize"),i(this.viewportSize,this.si),this.oi(),this.dispatch("viewportSize"),this.mainScroll.resize(this.opener.isOpen),!this.hasMouse&&window.matchMedia("(any-hover: hover)").matches&&this.mouseDetected(),this.dispatch("resize"))}applyBgOpacity(t){this.bgOpacity=Math.max(t,0),this.bg&&(this.bg.style.opacity=String(this.bgOpacity*this.options.bgOpacity))}mouseDetected(){var t;this.hasMouse||(this.hasMouse=!0,null===(t=this.element)||void 0===t||t.classList.add("pswp--has_mouse"))}ni(){this.updateSize(),/iPhone|iPad|iPod/i.test(window.navigator.userAgent)&&setTimeout((()=>{this.updateSize()}),500)}oi(){this.setScrollOffset(0,window.pageYOffset)}setScrollOffset(t,i){this.offset.x=t,this.offset.y=i,this.dispatch("updateScrollOffset")}ei(){this.element=t("pswp","div"),this.element.setAttribute("tabindex","-1"),this.element.setAttribute("role","dialog"),this.template=this.element,this.bg=t("pswp__bg","div",this.element),this.scrollWrap=t("pswp__scroll-wrap","section",this.element),this.container=t("pswp__container","div",this.scrollWrap),this.scrollWrap.setAttribute("aria-roledescription","carousel"),this.container.setAttribute("aria-live","off"),this.container.setAttribute("id","pswp__items"),this.mainScroll.appendHolders(),this.ui=new W(this),this.ui.init(),(this.options.appendToEl||document.body).appendChild(this.element)}getThumbBounds(){return function(t,i,s){const h=s.dispatch("thumbBounds",{index:t,itemData:i,instance:s});if(h.thumbBounds)return h.thumbBounds;const{element:e}=i;let n,o;if(e&&!1!==s.options.thumbSelector){const t=s.options.thumbSelector||"img";o=e.matches(t)?e:e.querySelector(t)}return o=s.applyFilters("thumbEl",o,i,t),o&&(n=i.thumbCropped?function(t,i,s){const h=t.getBoundingClientRect(),e=h.width/i,n=h.height/s,o=e>n?e:n,r=(h.width-i*o)/2,a=(h.height-s*o)/2,l={x:h.left+r,y:h.top+a,w:i*o};return l.innerRect={w:h.width,h:h.height,x:r,y:a},l}(o,i.width||i.w||0,i.height||i.h||0):function(t){const i=t.getBoundingClientRect();return{x:i.left,y:i.top,w:i.width}}(o)),s.applyFilters("thumbBounds",n,i,t)}(this.currIndex,this.currSlide?this.currSlide.data:this.hi,this)}canLoop(){return this.options.loop&&this.getNumItems()>2}ii(t){return window.matchMedia("(prefers-reduced-motion), (update: slow)").matches&&(t.showHideAnimationType="none",t.zoomAnimationDuration=0),{...st,...t}}}}));

// One local viewer for retained images and generated diagram SVGs.
(function () {
  "use strict";
  var shell, viewer;
  function open(items, index, trigger, cleanup) {
    if (!items.length || !window.PhotoSwipe || viewer) return false;
    if (!shell) {
      shell = document.createElement("dialog");
      shell.id = "modal-dossier-image-enlarge";
      shell.className = "research-media-dialog";
      shell.addEventListener("cancel", function(event) {
        event.preventDefault();
        if (viewer) viewer.close();
      });
      document.body.appendChild(shell);
    }
    shell.setAttribute("aria-label", trigger.getAttribute("aria-label") || trigger.textContent.trim() || uiLabel("image_enlarge"));
    shell.showModal();
    viewer = new PhotoSwipe({
      dataSource: items, index: index, appendToEl: shell,
      showHideAnimationType: "none", bgOpacity: 1,
      maxZoomLevel: 4, secondaryZoomLevel: function(levels) { return Math.max(1, levels.initial * 2); },
      closeTitle: uiLabel("modal_close"), zoomTitle: uiLabel("media_zoom"),
      arrowPrevTitle: uiLabel("media_previous"), arrowNextTitle: uiLabel("media_next"),
      errorMsg: uiLabel("image_unavailable"), returnFocus: false,
    });
    var instance = viewer;
    viewer.on("loadComplete", function(event) {
      var content = event.content, item = items[content.index], element = content.element;
      if (event.isError || !item || item.width || !element || !element.naturalWidth) return;
      // Inline lazy images may not have dimensions yet. Let PhotoSwipe load its
      // bounded neighbouring slides, then rebuild only that slide at exact size.
      item.width = element.naturalWidth; item.height = element.naturalHeight;
      queueMicrotask(function() {
        if (viewer === instance && !instance.isDestroying && shell.open) instance.refreshSlideContent(content.index);
      });
    });
    viewer.on("uiRegister", function() {
      viewer.ui.registerElement({
        name: "caption", order: 9, isButton: false, appendTo: "root",
        onInit: function(element, instance) {
          element.setAttribute("aria-live", "polite");
          instance.on("change", function() { element.textContent = instance.currSlide.data.caption || ""; });
        },
      });
    });
    viewer.on("destroy", function() {
      viewer = null;
      shell.close();
      shell.replaceChildren();
      if (cleanup) cleanup();
      if (trigger.isConnected && trigger.getClientRects().length) trigger.focus();
    });
    viewer.init();
    return true;
  }
  window.LixityResearchMedia = {open: open};
})();

// Lucide icon subset for Lixity UI
// Upstream: Lucide (https://lucide.dev/), ISC License, Copyright (c) 2026 Lucide Contributors
// Portions derived from Feather (MIT License, Copyright (c) 2013-2026 Cole Bemis)
(function () {
  "use strict";

  var ICONS = {
    // Navigation & Workspace
    "book-open": '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>',
    "archive": '<rect width="20" height="5" x="2" y="3" rx="1"/><path d="M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8"/><path d="M10 12h4"/>',
    "settings": '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>',
    "sliders": '<line x1="4" x2="4" y1="21" y2="14"/><line x1="4" x2="4" y1="10" y2="3"/><line x1="12" x2="12" y1="21" y2="12"/><line x1="12" x2="12" y1="8" y2="3"/><line x1="20" x2="20" y1="21" y2="16"/><line x1="20" x2="20" y1="12" y2="3"/><line x1="1" x2="7" y1="14" y2="14"/><line x1="9" x2="15" y1="8" y2="8"/><line x1="17" x2="23" y1="16" y2="16"/>',
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    "layout": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M3 9h18"/><path d="M9 21V9"/>',
    "eye": '<path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 .696 10.75 10.75 0 0 1-19.876 0"/><circle cx="12" cy="12" r="3"/>',

    // Alerts & Callouts
    "info": '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
    "lightbulb": '<path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"/><path d="M9 18h6"/><path d="M10 22h4"/>',
    "alert-circle": '<circle cx="12" cy="12" r="10"/><line x1="12" x2="12" y1="8" y2="12"/><line x1="12" x2="12.01" y1="16" y2="16"/>',
    "triangle-alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" x2="12" y1="9" y2="13"/><line x1="12" x2="12.01" y1="17" y2="17"/>',
    "shield-alert": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><line x1="12" x2="12" y1="8" y2="12"/><line x1="12" x2="12.01" y1="16" y2="16"/>',
    "help-circle": '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><path d="M12 17h.01"/>',
    "check-circle": '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><path d="m9 11 3 3L22 4"/>',
    "quote": '<path d="M16 3a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2 1 1 0 0 1 1 1v1a2 2 0 0 1-2 2 1 1 0 0 0-1 1v2a1 1 0 0 0 1 1 6 6 0 0 0 6-6V5a2 2 0 0 0-2-2z"/><path d="M5 3a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2 1 1 0 0 1 1 1v1a2 2 0 0 1-2 2 1 1 0 0 0-1 1v2a1 1 0 0 0 1 1 6 6 0 0 0 6-6V5a2 2 0 0 0-2-2z"/>',
    "bug": '<path d="m8 2 1.88 1.88"/><path d="M14.12 3.88 16 2"/><path d="M9 7.13v-1a3.003 3.003 0 1 1 6 0v1"/><path d="M12 20c-3.3 0-6-2.7-6-6v-3a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v3c0 3.3-2.7 6-6 6"/><path d="M12 20v-9"/><path d="M6.53 9C4.6 8.8 3 7.1 3 5"/><path d="M6 13H2"/><path d="M3 21c0-2.1 1.7-3.9 3.8-4"/><path d="M20.97 5c0 2.1-1.6 3.8-3.5 4"/><path d="M22 13h-4"/><path d="M17.2 17c2.1.1 3.8 1.9 3.8 4"/>',

    // Editor & Text formatting
    "bold": '<path d="M6 12h9a4 4 0 0 1 0 8H6v-8zm0-8h8a3.5 3.5 0 0 1 0 7H6V4z"/>',
    "italic": '<line x1="19" x2="10" y1="4" y2="4"/><line x1="14" x2="5" y1="20" y2="20"/><line x1="15" x2="9" y1="4" y2="20"/>',
    "heading": '<path d="M6 12h12"/><path d="M6 4v16"/><path d="M18 4v16"/>',
    "link": '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
    "code": '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>',
    "list": '<line x1="8" x2="21" y1="6" y2="6"/><line x1="8" x2="21" y1="12" y2="12"/><line x1="8" x2="21" y1="18" y2="18"/><line x1="3" x2="3.01" y1="6" y2="6"/><line x1="3" x2="3.01" y1="12" y2="12"/><line x1="3" x2="3.01" y1="18" y2="18"/>',
    "list-ordered": '<line x1="10" x2="21" y1="6" y2="6"/><line x1="10" x2="21" y1="12" y2="12"/><line x1="10" x2="21" y1="18" y2="18"/><path d="M4 6h1v4"/><path d="M4 10h2"/><path d="M6 18H4c0-1 2-2 2-3s-1-1.5-2-1"/>',
    "check-square": '<polyline points="9 11 12 14 22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>',
    "table": '<path d="M12 3v18"/><rect width="18" height="18" x="3" y="3" rx="2"/><path d="M3 9h18"/><path d="M3 15h18"/>',
    "image": '<rect width="18" height="18" x="3" y="3" rx="2" ry="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/>',
    "sigma": '<path d="M18 7V4H6l6 8-6 8h12v-3"/>',
    "undo": '<path d="M3 7v6h6"/><path d="M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13"/>',
    "redo": '<path d="M21 7v6h-6"/><path d="M3 17a9 9 0 0 1 9-9 9 9 0 0 1 6 2.3l3 2.7"/>',
    "pen-line": '<path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
    "maximize-2": '<path d="M8 3H5a2 2 0 0 0-2 2v3"/><path d="M21 8V5a2 2 0 0 0-2-2h-3"/><path d="M3 16v3a2 2 0 0 0 2 2h3"/><path d="M16 21h3a2 2 0 0 0 2-2v-3"/>',
    "teleprompter": '<rect width="16" height="18" x="4" y="3" rx="2"/><path d="M8 8h8"/><path d="m8 12 2 1.5L8 15"/><path d="M12 13.5h4"/>',
    "layout-grid": '<rect width="7" height="9" x="3" y="3" rx="1"/><rect width="7" height="5" x="14" y="3" rx="1"/><rect width="7" height="9" x="14" y="12" rx="1"/><rect width="7" height="5" x="3" y="16" rx="1"/>',
    "panel-right": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M14 3v18"/><path d="M17 8h1"/><path d="M17 12h1"/>',
    "git-compare": '<circle cx="18" cy="18" r="3"/><circle cx="6" cy="6" r="3"/><path d="M13 6h3a2 2 0 0 1 2 2v7"/><path d="M11 18H8a2 2 0 0 1-2-2V9"/>',
    "history": '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/>',
    "rotate-ccw": '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>',
    "save": '<path d="M15.2 3a2 2 0 0 1 1.4.6l3.8 3.8a2 2 0 0 1 .6 1.4V19a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M17 21v-7a1 1 0 0 0-1-1H8a1 1 0 0 0-1 1v7"/><path d="M7 3v4a1 1 0 0 0 1 1h7"/>',
    "arrow-left": '<path d="m12 19-7-7 7-7"/><path d="M19 12H5"/>',
    "arrow-right": '<path d="m12 5 7 7-7 7"/><path d="M5 12h14"/>',
    "folder-open": '<path d="m6 14 1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.54 6a2 2 0 0 1-1.95 1.5H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H18a2 2 0 0 1 2 2v2"/>',
    "message-square": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/><path d="M9 9h.01"/><path d="M15 9h.01"/><path d="M9 12h6"/>',
    "headphones": '<path d="M3 14h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a9 9 0 0 1 18 0v7a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3"/>',
    "arrow-up": '<path d="m5 12 7-7 7 7"/><path d="M12 19V5"/>',
    "chevron-up": '<path d="m18 15-6-6-6 6"/>',
    "panel-left": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M9 3v18"/>',
    "file-up": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M12 12v6"/><path d="m15 15-3-3-3 3"/>',
    "sparkles": '<path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z"/><path d="M20 3v4"/><path d="M22 5h-4"/>',
    "type": '<polyline points="4 7 4 4 20 4 20 7"/><line x1="9" x2="15" y1="20" y2="20"/><line x1="12" x2="12" y1="4" y2="20"/>',

    // Core Controls & Actions
    "check": '<polyline points="20 6 9 17 4 12"/>',
    "x": '<line x1="18" x2="6" y1="6" y2="18"/><line x1="6" x2="18" y1="6" y2="18"/>',
    "chevron-right": '<polyline points="9 18 15 12 9 6"/>',
    "chevron-down": '<polyline points="6 9 12 15 18 9"/>',
    "external-link": '<path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
    "file-text": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>',
    "map": '<polygon points="3 6 9 3 15 6 21 3 21 18 15 21 9 18 3 21"/><line x1="9" x2="9" y1="3" y2="18"/><line x1="15" x2="15" y1="6" y2="21"/>',
    "download": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" x2="12" y1="15" y2="3"/>',
    "share-2": '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><line x1="8.59" x2="15.42" y1="13.51" y2="17.49"/><line x1="15.41" x2="8.59" y1="6.51" y2="10.49"/>',
    "edit": '<path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/><path d="m15 5 4 4"/>',
    "trash-2": '<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/>',
    "tag": '<path d="M12.586 2.586A2 2 0 0 0 11.172 2H4a2 2 0 0 0-2 2v7.172a2 2 0 0 0 .586 1.414l8.704 8.704a2.426 2.426 0 0 0 3.42 0l6.58-6.58a2.426 2.426 0 0 0 0-3.42z"/><circle cx="7.5" cy="7.5" r=".5" fill="currentColor"/>',

    // Audio controls
    "mic": '<path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" x2="12" y1="19" y2="22"/>',
    "mic-off": '<line x1="2" x2="22" y1="2" y2="22"/><path d="M18.89 13.23A7.12 7.12 0 0 0 19 12v-2"/><path d="M5 10v2a7 7 0 0 0 12 5"/><path d="M15 9.34V5a3 3 0 0 0-5.68-1.33"/><path d="M9 9v3a3 3 0 0 0 5.12 2.12"/><line x1="12" x2="12" y1="19" y2="22"/>',
    "play": '<polygon points="6 3 20 12 6 21 6 3"/>',
    "pause": '<rect width="4" height="16" x="6" y="4"/><rect width="4" height="16" x="14" y="4"/>',
    "square": '<rect width="18" height="18" x="3" y="3" rx="2"/>',
    "volume-2": '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/>',
    "volume-x": '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="22" x2="16" y1="9" y2="15"/><line x1="16" x2="22" y1="9" y2="15"/>',
    "rotate-cw": '<path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/>',
    "command": '<path d="M18 3a3 3 0 0 0-3 3v12a3 3 0 0 0 3 3 3 3 0 0 0 3-3 3 3 0 0 0-3-3H6a3 3 0 0 0-3 3 3 3 0 0 0 3 3 3 3 0 0 0 3-3V6a3 3 0 0 0-3-3 3 3 0 0 0-3 3 3 3 0 0 0 3 3h12a3 3 0 0 0 3-3 3 3 0 0 0-3-3z"/>'
  };

  function svg(name, options) {
    if (typeof options === "string") options = { className: options };
    options = options || {};
    var inner = ICONS[name] || ICONS["info"];
    var size = options.size || 16;
    var strokeWidth = options.strokeWidth || 1.75;
    var cls = "lixity-icon" + (options.className ? " " + options.className : "");
    var aria = options.label ? ' role="img" aria-label="' + options.label.replace(/"/g, "&quot;") + '"' : ' aria-hidden="true"';
    return '<svg class="' + cls + '" viewBox="0 0 24 24" width="' + size + '" height="' + size + '" fill="none" stroke="currentColor" stroke-width="' + strokeWidth + '" stroke-linecap="round" stroke-linejoin="round"' + aria + '>' + inner + '</svg>';
  }

  function create(name, options) {
    var template = document.createElement("template");
    template.innerHTML = svg(name, options);
    return template.content.firstElementChild;
  }

  function replace(container) {
    if (!container) return;
    var elements = container.querySelectorAll("[data-icon]");
    elements.forEach(function (el) {
      var iconName = el.getAttribute("data-icon");
      var size = Number(el.getAttribute("data-icon-size")) || 16;
      var label = el.getAttribute("data-icon-label") || "";
      var cls = el.className;
      var node = create(iconName, { size: size, className: cls, label: label });
      el.replaceWith(node);
    });
  }

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", function () { replace(document.body); });
    } else if (document.body) {
      replace(document.body);
    }
  }

  window.LixityIcons = {
    has: function (name) { return Object.prototype.hasOwnProperty.call(ICONS, name); },
    names: function () { return Object.keys(ICONS); },
    svg: svg,
    render: svg,
    create: create,
    replace: replace
  };
})();

// Shared entry point for the vendored Preact + HTM component layer.
//
// Panels render through LixityComponents.mount() so the component layer owns
// its host subtree. Preact appends into a container that still carries
// server-rendered markup (the first render keeps unmatched placeholder
// elements), so the first mount clears the host instead of leaving the
// server-side loading placeholder beside the rendered tree.
//
// Load order: after the vendor files, before any panel that renders
// components (see _JS_FILES in lixity/ui/dashboard.py).
(function () {
  "use strict";
  var SHARED_CHROME_SELECTOR = [
    "#manuscript-reader-controls",
    ".manuscript-reading .toolbar",
    ".teleprompter-toolbar",
    ".pane-ribbon",
    ".research-pane-navigation"
  ].join(", ");
  var SHARED_TOOLBAR_SELECTOR = [
    ".manuscript-reader-controls",
    ".toolbar",
    ".selection-toolbar",
    ".pane-ribbon",
    ".research-pane-navigation",
    "[role=toolbar]"
  ].join(", ");

  var _cachedLabelsRaw = null;
  var _cachedLabelsMap = {};
  var scriptNonce = typeof document !== "undefined" && document.currentScript ? document.currentScript.nonce : "";
  var optionalScriptPromises = Object.create(null);
  var jumpBarParts = new WeakMap();
  var pendingButtonFocus = new WeakSet();
  function notifySavedExport(outcome) {
    if (outcome?.saved && outcome.path) {
      window.LixityDesktopBridge?.notifySavedExport?.(outcome);
    }
  }
  // Native cancellation resolves normally. Rejecting writes must stay visible
  // even when a caller has no inline status area. Never expose native errors.
  async function saveDownload(write) {
    try {
      var outcome = await write();
      if (typeof outcome?.saved !== "boolean") throw new Error("Missing save outcome");
      notifySavedExport(outcome);
      return outcome.saved;
    } catch {
      if (window.LixityDesktopBridge) window.LixityDesktopBridge.notifyFailure("desktop_save_failed");
      else window.alert(_uiLabel("desktop_save_failed"));
      return false;
    }
  }
  function readUiLabels() {
    var raw = (typeof document !== "undefined" && document.body && document.body.dataset)
      ? (document.body.dataset.uiLabels || "")
      : "";
    if (raw !== _cachedLabelsRaw) {
      _cachedLabelsRaw = raw;
      try { _cachedLabelsMap = raw ? JSON.parse(raw) : {}; } catch (_) { _cachedLabelsMap = {}; }
    }
    return _cachedLabelsMap;
  }
  function _uiLabel(key) {
    var map = readUiLabels();
    return Object.prototype.hasOwnProperty.call(map, key) && map[key] ? map[key] : key;
  }
  function _uiFormat(key, values) {
    var template = typeof window.uiLabel === "function" ? window.uiLabel(key) : _uiLabel(key);
    return String(template).replace(/\{([a-z_]+)\}/g, function (match, name) {
      return values && Object.prototype.hasOwnProperty.call(values, name) ? String(values[name]) : match;
    });
  }
  function _uiCountFormat(key, count, values) {
    var map = readUiLabels();
    var singular = key + "_one";
    var chosen = count === 1 && Object.prototype.hasOwnProperty.call(map, singular) ? singular : key;
    var payload = Object.assign({}, values || {});
    if (!Object.prototype.hasOwnProperty.call(payload, "count")) payload.count = count;
    return _uiFormat(chosen, payload);
  }
  window.LixityLabels = {
    get: _uiLabel,
    format: _uiFormat,
    countFormat: _uiCountFormat,
    all: readUiLabels
  };
  if (typeof window.uiLabel !== "function") window.uiLabel = _uiLabel;
  if (typeof window.uiFormat !== "function") window.uiFormat = _uiFormat;
  if (typeof window.uiCountFormat !== "function") window.uiCountFormat = _uiCountFormat;

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }
  if (typeof window.escapeHtml !== "function") window.escapeHtml = escapeHtml;

  // The desktop dialog plugin replaces window.confirm with an async function.
  // Use the same explicit confirmation controls in the browser and the app.
  function confirmAction(question, action) {
    var previous = document.getElementById("action-confirmation");
    if (previous?.open) return Promise.resolve(false);
    previous?.remove();
    var dialog = document.createElement("dialog");
    dialog.id = "action-confirmation";
    dialog.className = "lixity-modal";
    dialog.setAttribute("aria-labelledby", "action-confirmation-heading");
    dialog.innerHTML = '<form method="dialog" class="modal-card">' +
      '<div class="modal-header"><h2 id="action-confirmation-heading"></h2></div>' +
      '<div class="modal-footer"><button type="submit" class="ctl" value="cancel" autofocus></button>' +
      '<button type="submit" class="ctl primary" value="confirm"></button></div></form>';
    dialog.querySelector("h2").textContent = question;
    dialog.querySelector('[value="cancel"]').textContent = _uiLabel("modal_cancel");
    dialog.querySelector('[value="confirm"]').textContent = action;
    return new Promise(function (resolve) {
      dialog.addEventListener("close", function () {
        dialog.remove();
        resolve(dialog.returnValue === "confirm");
      }, {once: true});
      document.body.append(dialog);
      dialog.showModal();
    });
  }

  function applyTheme(theme) {
    if (theme !== "dark" && theme !== "light") return;
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("lixity-theme", theme); } catch (_) { /* The theme still applies to this page. */ }
  }

  function toggleTheme() {
    var theme = document.documentElement.dataset.theme;
    var isDark = theme ? theme === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
    applyTheme(isDark ? "light" : "dark");
  }

  try {
    if (!document.documentElement.dataset.theme) applyTheme(localStorage.getItem("lixity-theme"));
  } catch (_) { /* The system color scheme remains available. */ }

  var PROJECT_TOKEN_PATTERN = /^[a-f0-9]{64}$/;
  var MANUSCRIPT_TOKEN_HOST_SELECTOR = "#manuscript-pdf-form, #workspace-reader";

  function isProjectToken(value) {
    return typeof value === "string" && PROJECT_TOKEN_PATTERN.test(value);
  }

  // Callers keep their own stale-response checks before applying updated tokens.
  function syncProjectTokens(tokens, options) {
    var payload = tokens || {};
    var opts = options || {};
    var body = opts.body || (typeof document !== "undefined" ? document.body : null);
    var settingsForm = opts.settingsForm || (typeof document !== "undefined" ? document.getElementById("settings-form") : null);
    var synced = { projectToken: null, manuscriptProjectToken: null };
    if (isProjectToken(payload.project_token)) {
      if (settingsForm) settingsForm.dataset.projectToken = payload.project_token;
      synced.projectToken = payload.project_token;
    }
    if (body && isProjectToken(payload.manuscript_project_token)) {
      var previous = typeof opts.previousManuscriptToken === "string"
        ? opts.previousManuscriptToken
        : (body.dataset.manuscriptProjectToken || "");
      body.dataset.manuscriptProjectToken = payload.manuscript_project_token;
      document.querySelectorAll(MANUSCRIPT_TOKEN_HOST_SELECTOR).forEach(function (host) {
        if (!previous || host.dataset.projectToken === previous) {
          host.dataset.projectToken = payload.manuscript_project_token;
        }
      });
      synced.manuscriptProjectToken = payload.manuscript_project_token;
    }
    return synced;
  }

  window.LixityComponents = {
    CHROME_SELECTOR: SHARED_CHROME_SELECTOR,
    TOOLBAR_SELECTOR: SHARED_TOOLBAR_SELECTOR,
    isProjectToken: isProjectToken,
    syncProjectTokens: syncProjectTokens,
    escapeHtml: escapeHtml,
    escapeAttr: escapeHtml,
    applyTheme: applyTheme,
    toggleTheme: toggleTheme,
    uiLabel: _uiLabel,
    uiFormat: _uiFormat,
    uiCountFormat: _uiCountFormat,
    confirmAction: confirmAction,
    changeSelectOption: function (select, value) {
      if (!select || select.disabled || !Array.from(select.options).some(function(option) {
        return option.value === value && !option.disabled && !option.parentElement.disabled;
      })) return false;
      select.value = value;
      select.dispatchEvent(new Event("change", {bubbles:true}));
      return true;
    },
    scopedLabel: function (prefix, aliases) {
      return function (key) {
        var mapped = aliases && Object.prototype.hasOwnProperty.call(aliases, key) ? aliases[key] : null;
        var resolvedKey = mapped || (prefix ? prefix + key : key);
        return typeof window.uiLabel === "function" ? window.uiLabel(resolvedKey) : _uiLabel(resolvedKey);
      };
    },
    setControlLabel: function (control, name) {
      // Icon controls share one name with accessibility and keyboard/pointer help.
      // Leave the attributes in place when a playback or status update repeats them.
      if (control.getAttribute("aria-label") !== name) control.setAttribute("aria-label", name);
      if (control.dataset.help !== name) control.dataset.help = name;
      if (control.hasAttribute("title")) control.removeAttribute("title");
    },
    setStatus: function (elOrId, message, state, options) {
      var el = typeof elOrId === "string" ? document.getElementById(elOrId) : elOrId;
      if (!el) return null;
      var opts = options || {};
      var baseClass = opts.baseClass || "ctl-status";
      var text = message == null ? "" : String(message);
      var cls = !text && !state ? "" : state === true ? "ok" : state === false ? "err" : (state || "");
      var className = baseClass + (cls ? " " + cls : "");
      var prefix = opts.prefix && cls === "ok" ? "✓ " : (opts.prefix && cls === "err" ? "✗ " : "");
      var contents = text ? prefix + text : "";
      // Preserve the live region when a refresh repeats the same state.
      if (el.className !== className) el.className = className;
      if (el.firstElementChild || el.textContent !== contents) el.textContent = contents;
      return el;
    },
    setButtonPending: function (button, pending) {
      if (!button) return;
      if (pending) {
        if (document.activeElement === button) pendingButtonFocus.add(button);
        button.setAttribute("aria-busy", "true");
        button.disabled = true;
        return;
      }
      button.removeAttribute("aria-busy");
      button.disabled = false;
      // Disabling the focused button can send focus to the document. Leave
      // any newer target alone when the author continues elsewhere.
      if (pendingButtonFocus.delete(button) && document.activeElement === document.body && button.getClientRects().length) {
        button.focus({ preventScroll: true });
      }
    },
    isDesktop: function () {
      return Boolean(window.lixityDesktop && window.lixityDesktop.version >= 1);
    },
    saveExport: function (request, filename, isCurrent) {
      var desktop = window.lixityDesktop;
      if (typeof desktop?.saveExport !== "function") return null;
      return desktop.saveExport(request, filename).then(function (outcome) {
        if (!isCurrent || isCurrent()) notifySavedExport(outcome);
        return outcome;
      });
    },
    saveDownload: saveDownload,
    downloadBlob: function (blob, filename, revokeMs) {
      if (window.lixityDesktop && typeof window.lixityDesktop.saveBlob === "function") {
        return saveDownload(() => window.lixityDesktop.saveBlob(blob, filename || "download"));
      }
      var url = URL.createObjectURL(blob);
      var link = document.createElement("a");
      link.href = url;
      if (filename) link.download = filename;
      link.click();
      setTimeout(function () { URL.revokeObjectURL(url); }, typeof revokeMs === "number" ? revokeMs : 1500);
      return url;
    },
    openManuscriptPdf: function () {
      var disclosure = document.getElementById("manuscript-pdf");
      if (!disclosure) return;
      var projectActions = disclosure.closest("#project-actions");
      if (projectActions) projectActions.open = true;
      disclosure.open = true;
      var layout = document.getElementById("manuscript-pdf-layout");
      (layout && !layout.disabled ? layout : disclosure.querySelector("summary"))?.focus();
    },
    readPdfBlob: async function (response) {
      if (!response.ok) {
        var error = new Error("PDF unavailable");
        error.status = response.status;
        try {
          var data = await response.json();
          if (typeof data?.code === "string") error.serverCode = data.code;
          if (typeof data?.message === "string") error.serverMessage = data.message;
        } catch (_) { /* The caller supplies its localized default message. */ }
        throw error;
      }
      var mime = (response.headers.get("Content-Type") || "").split(";")[0].trim().toLowerCase();
      if (mime !== "application/pdf") throw new Error("PDF unavailable");
      var blob = await response.blob();
      if ((await blob.slice(0, 5).text()) !== "%PDF-") throw new Error("PDF unavailable");
      return blob;
    },
    request: function (url, options) {
      var opts = options ? Object.assign({}, options) : {};
      var silentLog = Boolean(opts.silentLog);
      var timeoutMs = typeof opts.timeoutMs === "number" && opts.timeoutMs > 0 ? opts.timeoutMs : 0;
      delete opts.silentLog;
      delete opts.timeoutMs;
      var controller = null;
      var timer = null;
      if (timeoutMs && !opts.signal && typeof AbortController === "function") {
        controller = new AbortController();
        opts.signal = controller.signal;
        timer = setTimeout(function () { controller.abort(); }, timeoutMs);
      }
      var t0 = typeof performance !== "undefined" ? performance.now() : 0;
      return fetch(url, opts).then(function (response) {
        if (timer) clearTimeout(timer);
        if (!silentLog && window.LixityLog && typeof window.LixityLog.api === "function") {
          var elapsed = typeof performance !== "undefined" ? performance.now() - t0 : 0;
          window.LixityLog.api((opts && opts.method) || "GET", url, elapsed, response.status);
        }
        return response;
      }, function (error) {
        if (timer) clearTimeout(timer);
        throw error;
      });
    },
    jsonApi: async function (url, options, responseType) {
      try {
        // Callers may destructure this method; never depend on `this` here.
        var host = this && typeof this.request === "function" ? this : window.LixityComponents;
        var response = await host.request(url, options);
        var data;
        if (response.ok && responseType === "markdown") {
          if (!/^text\/(markdown|plain)\b/i.test(response.headers.get("Content-Type") || "")) {
            throw new Error(window.uiLabel("research_matrix_failed"));
          }
          data = { ok: true, text: await response.text() };
        } else {
          data = await response.json();
        }
        if (!data || typeof data !== "object" || Array.isArray(data)) data = { ok: false };
        if (!response.ok) data.ok = false;
        data.http_status = response.status;
        return data;
      } catch (error) {
        return { ok: false, message: String(error), http_status: 0 };
      }
    },
    postJson: function (url, payload, options) {
      var opts = Object.assign({ method: "POST" }, options || {});
      opts.headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
      opts.body = JSON.stringify(payload == null ? {} : payload);
      var host = this && typeof this.jsonApi === "function" ? this : window.LixityComponents;
      return host.jsonApi(url, opts);
    },
    loadOptionalScript: function (elementId) {
      if (optionalScriptPromises[elementId]) return optionalScriptPromises[elementId];
      var promise = (async function () {
        var bundled = document.getElementById(elementId);
        if (!bundled) throw new Error("Optional script unavailable: " + elementId);
        var script = document.createElement("script");
        if (scriptNonce) script.nonce = scriptNonce;
        try {
          if (bundled.dataset.src) {
            script.src = bundled.dataset.src;
            await new Promise(function (resolve, reject) {
              script.onload = resolve;
              script.onerror = function () { reject(new Error("Optional script unavailable: " + elementId)); };
              document.head.appendChild(script);
            });
          } else {
            script.textContent = JSON.parse(bundled.textContent);
            document.head.appendChild(script);
          }
        } finally {
          script.remove();
        }
        bundled.remove();
      })().catch(function (error) {
        delete optionalScriptPromises[elementId];
        throw error;
      });
      optionalScriptPromises[elementId] = promise;
      return promise;
    },
    el: function (tag, props) {
      var node = document.createElement(tag);
      if (typeof props === "string") {
        if (props) node.className = props;
      } else if (props && typeof props === "object") {
        if (props.className) node.className = props.className;
        if (props.id) node.id = props.id;
        if (props.type) node.type = props.type;
        if (props.text != null) node.textContent = String(props.text);
        if (props.title != null) node.title = String(props.title);
        if (props.value != null) node.value = String(props.value);
        if (props.hidden !== undefined) node.hidden = Boolean(props.hidden);
        if (props.disabled !== undefined) node.disabled = Boolean(props.disabled);
        if (props.dataset) {
          Object.keys(props.dataset).forEach(function (k) {
            if (props.dataset[k] !== undefined && props.dataset[k] !== null) {
              node.dataset[k] = String(props.dataset[k]);
            }
          });
        }
        if (props.attrs) {
          Object.keys(props.attrs).forEach(function (k) {
            if (props.attrs[k] !== undefined && props.attrs[k] !== null) {
              node.setAttribute(k, String(props.attrs[k]));
            }
          });
        }
        if (props.on) {
          Object.keys(props.on).forEach(function (evt) {
            if (typeof props.on[evt] === "function") node.addEventListener(evt, props.on[evt]);
          });
        }
      }
      for (var i = 2; i < arguments.length; i++) {
        var child = arguments[i];
        if (child === null || child === undefined || child === false) continue;
        if (Array.isArray(child)) {
          child.forEach(function (item) {
            if (item !== null && item !== undefined && item !== false) {
              node.appendChild(typeof item === "string" ? document.createTextNode(item) : item);
            }
          });
        } else {
          node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
        }
      }
      return node;
    },
    cpOffsets: function (text) {
      var offsets = [0], offset = 0;
      for (var ch of String(text || "")) { offset += ch.length; offsets.push(offset); }
      return offsets;
    },
    textRangeMap: function (prose) {
      var nodes = [], offset = 0, walker = document.createTreeWalker(prose, NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) {
        var node = walker.currentNode;
        nodes.push({node:node, start:offset, end:offset + node.length});
        offset += node.length;
      }
      function point(at) {
        if (!nodes.length) return {node:prose, offset:0};
        var low = 0, high = nodes.length - 1;
        while (low < high) {
          var middle = Math.floor((low + high) / 2);
          if (nodes[middle].end < at) low = middle + 1; else high = middle;
        }
        return {node:nodes[low].node, offset:at - nodes[low].start};
      }
      return function(left, right) {
        var range = document.createRange(), start = point(left), end = point(right);
        range.setStart(start.node, start.offset); range.setEnd(end.node, end.offset);
        return range;
      };
    },
    utf16ToCp: function (text, utf16Pos) {
      var str = String(text || ""), cp = 0, i = 0;
      while (i < utf16Pos && i < str.length) {
        var code = str.codePointAt(i);
        i += code > 0xffff ? 2 : 1;
        cp += 1;
      }
      return cp;
    },
    literalWhitespaceRegex: function (text, flags) {
      var trimmed = String(text == null ? "" : text).trim();
      if (!trimmed) return null;
      var parts = trimmed.split(/\s+/).map(function (part) {
        return part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      });
      return new RegExp(parts.join("\\s+"), flags || "i");
    },
    scrollIntoViewSafe: function (target, options) {
      if (!target || typeof target.scrollIntoView !== "function") return;
      var opts = Object.assign({ block: "start", inline: "nearest" }, options || {});
      var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (reduced) opts.behavior = "instant";
      target.scrollIntoView(opts);
    },
    ensureJumpBar: function (id, className, anchorEl) {
      var bar = document.getElementById(id);
      if (bar) return bar;
      bar = this.el("div", {
        id: id,
        className: "passage-jump-bar " + className,
        hidden: true,
        attrs: { role: "region" }
      });
      var toolbar = anchorEl && anchorEl.closest("#analysis-outline-document")?.querySelector(".toolbar");
      if (toolbar) toolbar.appendChild(bar);
      else if (anchorEl && anchorEl.before) anchorEl.before(bar);
      return bar;
    },
    renderJumpBar: function (bar, config) {
      if (!bar) return;
      if (!config || !config.visible) {
        bar.hidden = true;
        return;
      }
      var el = this.el.bind(this);
      var parts = jumpBarParts.get(bar);
      if (!parts) {
        var info = el("span", { attrs: { role: "status" } });
        var previous = el("button", { type: "button", className: "ctl ctl-sm ctl-icon" });
        var next = el("button", { type: "button", className: "ctl ctl-sm ctl-icon" });
        var close = el("button", { type: "button", className: "ctl ctl-sm ctl-icon" });
        previous.append(window.LixityIcons?.create("arrow-left") || "←");
        next.append(window.LixityIcons?.create("arrow-right") || "→");
        close.append(window.LixityIcons?.create("x") || "✕");
        parts = { info: info, previous: previous, next: next, close: close };
        jumpBarParts.set(bar, parts);
        bar.replaceChildren(info, el("div", "passage-jump-actions", previous, next, close));
      }
      parts.info.className = "passage-jump-label" + (config.labelClass ? " " + config.labelClass : "");
      if (parts.info.textContent !== config.label) parts.info.textContent = config.label || "";
      parts.previous.setAttribute("aria-label", config.prevLabel || _uiLabel("evidence_previous"));
      parts.next.setAttribute("aria-label", config.nextLabel || _uiLabel("evidence_next"));
      parts.close.setAttribute("aria-label", config.closeLabel || _uiLabel("evidence_close"));
      for (const control of [parts.previous, parts.next, parts.close]) {
        control.dataset.help = control.getAttribute("aria-label");
      }
      parts.previous.onclick = config.onPrev || null;
      parts.next.onclick = config.onNext || null;
      parts.previous.disabled = Boolean(config.previousDisabled);
      parts.next.disabled = Boolean(config.nextDisabled);
      parts.close.onclick = config.onClose || null;
      bar.setAttribute("aria-label", config.regionLabel || config.label || _uiLabel("evidence_inspect"));
      bar.hidden = false;
    },
    html: typeof htm === "function" && typeof preact !== "undefined" && preact && typeof preact.h === "function"
      ? htm.bind(preact.h) : null,
    icon: function (name, options) {
      var markup = window.LixityIcons && typeof window.LixityIcons.render === "function"
        ? window.LixityIcons.render(name, options)
        : "";
      return preact.h("span", {
        className: "lixity-icon-slot",
        "aria-hidden": "true",
        dangerouslySetInnerHTML: { __html: markup }
      });
    },
    // Dynamic editors share the same field markup as server-rendered forms.
    createField: function (parent, spec) {
      var type = spec.type || "text", checkbox = type === "checkbox";
      var wrapper = document.createElement("label"), label = document.createElement("span");
      wrapper.className = checkbox ? "form-checkbox" : "setting-field";
      if (!checkbox) label.className = "form-label";
      label.textContent = spec.label;
      var input = document.createElement(type === "select" || type === "textarea" ? type : "input");
      if (input.tagName === "INPUT") input.type = type;
      if (!checkbox) input.className = "ctl";
      if (spec.id) input.id = spec.id;
      if (spec.help) input.dataset.help = spec.help;
      if (checkbox) { input.checked = spec.value === true; wrapper.append(input, label); }
      else {
        input.value = spec.value == null ? "" : spec.value;
        var control = input;
        if (type === "select" && window.LixityIcons) {
          control = this.el("span", {className: "ctl-select"});
          control.append(input, window.LixityIcons.create("chevron-down"));
        }
        wrapper.append(label, control);
      }
      parent.appendChild(wrapper);
      return input;
    },
    recordLabel: function (record, fallback) {
      if (record) {
        for (var key of ["title", "name"]) {
          if (typeof record[key] === "string" && record[key].trim()) return record[key].trim();
        }
      }
      return fallback;
    },
    workspaceLeft: function () {
      var shell = document.querySelector(".workspace-shell");
      return shell && getComputedStyle(shell).position === "fixed" ? shell.getBoundingClientRect().right : 0;
    },
    overlaySpace: function (node) {
      var host = node.offsetParent;
      if (!host) return {left: 0, top: 0, bounds: null};
      var rect = host.getBoundingClientRect();
      var left = rect.left + host.clientLeft, top = rect.top + host.clientTop;
      return {left: left - host.scrollLeft, top: top - host.scrollTop,
        bounds: {left: left, top: top, right: left + host.clientWidth, bottom: top + host.clientHeight}};
    },
    placeOverlay: function (node, left, top, space) {
      space = space || this.overlaySpace(node);
      node.style.left = (left - space.left) + "px";
      node.style.top = (top - space.top) + "px";
    },
    placeClampedOverlay: function (node, left, top, options) {
      var opts = options || {};
      var gutter = typeof opts.gutter === "number" ? opts.gutter : 8;
      var bounds = opts.bounds || node.getBoundingClientRect();
      var space = opts.space || this.overlaySpace(node);
      var minLeft = this.workspaceLeft() + gutter;
      var maxLeft = Math.max(gutter, window.innerWidth - bounds.width - gutter);
      var maxTop = Math.max(gutter, window.innerHeight - bounds.height - gutter);
      this.placeOverlay(
        node,
        Math.min(maxLeft, Math.max(minLeft, left)),
        Math.max(gutter, Math.min(maxTop, top)),
        space
      );
    },
    // Keep floating overlays hidden with transitions suppressed while computing
    // viewport coordinates so the first painted frame never flashes at (0, 0).
    measureOverlay: function (node, fn) {
      var prevVisibility = node.style.visibility;
      var prevTransition = node.style.transition;
      node.style.transition = "none";
      node.style.visibility = "hidden";
      try {
        return fn();
      } finally {
        node.style.visibility = prevVisibility;
        void node.offsetWidth;
        node.style.transition = prevTransition;
      }
    },
    mount: function (host, vnode) {
      if (!host.__lixityMounted) {
        host.replaceChildren();
        host.__lixityMounted = true;
      }
      preact.render(vnode, host);
    },
    unmount: function (host) {
      host.replaceChildren();
      preact.render(null, host);
      host.__lixityMounted = false;
    },
    renderTagSuggestions: function (hostOrId, entries, headingLabel) {
      var host = typeof hostOrId === "string" ? document.getElementById(hostOrId) : hostOrId;
      if (!host) return;
      var inputId = host.getAttribute("data-tag-suggestions-for") || "";
      var normalized = (entries || []).map(function (entry) {
        if (typeof entry === "string") return { value: entry.trim(), label: entry.trim() };
        return {
          value: String((entry && entry.value) || "").trim(),
          label: String((entry && (entry.label || entry.value)) || "").trim()
        };
      }).filter(function (item) { return Boolean(item.value); });
      var seen = Object.create(null);
      var unique = [];
      normalized.forEach(function (item) {
        if (!seen[item.value]) { seen[item.value] = true; unique.push(item); }
      });
      if (!unique.length) {
        host.hidden = true;
        host.replaceChildren();
        return;
      }
      var frag = document.createDocumentFragment();
      if (headingLabel) {
        var note = document.createElement("span");
        note.className = "ctl-note";
        note.textContent = headingLabel;
        frag.appendChild(note);
      }
      unique.forEach(function (item) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "ctl ctl-sm";
        btn.setAttribute("data-tag-pick", item.value);
        if (inputId) btn.setAttribute("data-tag-target", inputId);
        btn.setAttribute("aria-pressed", "false");
        btn.textContent = item.label;
        frag.appendChild(btn);
      });
      host.replaceChildren(frag);
      host.hidden = false;
      var targetInput = inputId ? document.getElementById(inputId) : null;
      if (targetInput) this.syncTagChips(targetInput);
    },
    syncTagChips: function (inputEl) {
      if (!inputEl || !inputEl.id) return;
      var values = String(inputEl.value || "").split(",").map(function (s) { return s.trim(); }).filter(Boolean);
      document.querySelectorAll('[data-tag-suggestions-for="' + inputEl.id + '"] [data-tag-pick]').forEach(function (btn) {
        var active = values.indexOf(btn.getAttribute("data-tag-pick")) !== -1;
        btn.classList.toggle("active", active);
        btn.setAttribute("aria-pressed", String(active));
      });
    },
    appendMarkdownBlock: function (existing, block) {
      if (!existing || /\n\r?\n$/.test(existing)) return existing + block;
      return existing + (existing.endsWith("\n") ? "\n" : "\n\n") + block;
    },
    syncEmptySelect: function (selectOrId) {
      var select = typeof selectOrId === "string" ? document.getElementById(selectOrId) : selectOrId;
      if (!select) return;
      var hintId = select.getAttribute("data-empty-hint");
      var hint = hintId ? document.getElementById(hintId) : null;
      if (!hint) return;
      var empty = select.options.length === 0;
      hint.hidden = !empty;
      select.hidden = empty;
    },
  };

  (function initLixityFormHelpers() {
    document.addEventListener("click", function (event) {
      var tplBtn = event.target.closest("[data-template-target]");
      if (tplBtn) {
        var target = document.getElementById(tplBtn.getAttribute("data-template-target") || "");
        var body = tplBtn.getAttribute("data-template-body") || "";
        if (target && body) {
          target.value = window.LixityComponents.appendMarkdownBlock(target.value, body);
          target.dispatchEvent(new Event("input", {bubbles: true}));
          target.focus();
        }
        var tagTargetId = tplBtn.getAttribute("data-template-tag-target");
        var tagVal = tplBtn.getAttribute("data-template-tag");
        if (tagTargetId && tagVal) {
          var tagInput = document.getElementById(tagTargetId);
          if (tagInput) {
            var parts = tagInput.value.split(",").map(function (s) { return s.trim(); }).filter(Boolean);
            if (parts.indexOf(tagVal) === -1) parts.push(tagVal);
            tagInput.value = parts.join(", ");
            window.LixityComponents.syncTagChips(tagInput);
          }
        }
        return;
      }

      var pickBtn = event.target.closest("[data-tag-pick]");
      if (pickBtn) {
        var picked = pickBtn.getAttribute("data-tag-pick");
        var input = document.getElementById(pickBtn.getAttribute("data-tag-target") || "");
        if (picked && input) {
          var current = input.value.split(",").map(function (s) { return s.trim(); }).filter(Boolean);
          var idx = current.indexOf(picked);
          if (idx === -1) current.push(picked);
          else current.splice(idx, 1);
          input.value = current.join(", ");
          window.LixityComponents.syncTagChips(input);
          input.focus();
        }
      }
    });

    document.addEventListener("input", function (event) {
      var input = event.target.closest('[data-tag-input="true"]');
      if (input) window.LixityComponents.syncTagChips(input);
    });
  })();

  // Central distraction-free chrome controller (Headroom scroll-direction + idle timeout).
  // Anchors auto-hide behavior across reader, editor, saved-revision reader, and teleprompter
  // toolbars without shifting document layout or breaking keyboard focus (:focus-within).
  (function initLixityChrome() {
    var CHROME_SELECTOR = SHARED_CHROME_SELECTOR;
    var IDLE_MS = 3500;
    var DOWN_DELTA_THRESHOLD = 36;
    var UP_DELTA_THRESHOLD = -16;
    var TOP_PIN_THRESHOLD = 64;
    var TOP_HOVER_ZONE = 72;

    var hidden = false;
    var idleTimer = 0;
    var userScrollUntil = 0;
    var accumDelta = 0;
    var lastScrollTops = new WeakMap();

    function isPrimaryScrollTarget(target) {
      if (!target || target === document || target === document.documentElement || target === document.body) {
        return true;
      }
      return Boolean(
        target.nodeType === 1 &&
        target.matches(".teleprompter-scroll-pane")
      );
    }

    function getScrollTop(target) {
      if (!target || target === document || target === document.documentElement || target === document.body) {
        return window.scrollY || document.documentElement.scrollTop || 0;
      }
      return target.scrollTop || 0;
    }

    function getActiveScrollDepth() {
      var telePane = document.querySelector("#teleprompter-modal:not([hidden]) .teleprompter-scroll-pane");
      if (telePane) return telePane.scrollTop || 0;
      return window.scrollY || document.documentElement.scrollTop || 0;
    }

    function shouldHoldVisible() {
      if (!document.body) return true;
      // Save state and the way back to the reader must stay in view while writing.
      if (document.body.matches('.manuscript-writing[data-workspace-view="analysis"]:not(.teleprompter-open)')) return true;
      // Reviewing measurements requires the metric picker and the way back
      // to the text even after the pointer and keyboard leave the toolbar.
      if (document.body.matches(
        '.manuscript-reading.workbench-analysis[data-workspace-view="analysis"]' +
        ":not(.reader-focus, .manuscript-writing, .teleprompter-open)"
      )) return true;
      if (document.documentElement.style.fontSize === "200%" || window.innerHeight <= 500) return true;
      var active = document.activeElement;
      if (active && active !== document.body && active.closest && active.closest(CHROME_SELECTOR)) {
        return true;
      }
      if (document.querySelector(".reader-settings[open], #manuscript-versions[open]")) return true;
      if (Array.from(document.querySelectorAll(".passage-jump-bar:not([hidden])")).some(function (bar) {
        return bar.getClientRects().length > 0;
      })) return true;
      var ctxMenu = document.getElementById("manuscript-context-menu");
      if (ctxMenu && !ctxMenu.hidden) return true;
      var selTools = document.getElementById("manuscript-selection-tools");
      if (selTools && !selTools.hidden) return true;
      var search = document.getElementById("text-search");
      if (search && (document.activeElement === search || search.value.trim().length > 0)) return true;
      if (document.body.classList.contains("text-search-active")) return true;
      var saveStatus = document.querySelector("#manuscript-save-status");
      if (saveStatus && (saveStatus.dataset.state === "conflict" || saveStatus.dataset.state === "error")) {
        return true;
      }
      var recovery = document.querySelector("#manuscript-recovery");
      if (recovery && recovery.value) return true;
      return false;
    }

    function canAutoHideByIdle() {
      if (!document.body || shouldHoldVisible()) return false;
      if (document.body.classList.contains("reader-focus")) return true;
      if (document.querySelector("#teleprompter-modal:not([hidden])")) return true;
      if (
        document.body.classList.contains("manuscript-reading") &&
        !document.body.classList.contains("workbench-overview") &&
        getActiveScrollDepth() > TOP_PIN_THRESHOLD
      ) {
        return true;
      }
      return false;
    }

    function applyState(nextHidden) {
      if (hidden === nextHidden) return;
      hidden = nextHidden;
      if (document.body) {
        document.body.classList.toggle("chrome-autohidden", hidden);
      }
    }

    function scheduleIdle() {
      clearTimeout(idleTimer);
      idleTimer = setTimeout(function () {
        if (canAutoHideByIdle()) {
          applyState(true);
        }
      }, IDLE_MS);
    }

    function show() {
      accumDelta = 0;
      applyState(false);
      scheduleIdle();
    }

    function hide() {
      if (!hidden && !shouldHoldVisible()) {
        applyState(true);
      }
    }

    function markUserScrollGesture(event) {
      if (event && event.type === "wheel" && typeof event.deltaY === "number") {
        userScrollUntil = performance.now() + 450;
        if (event.deltaY < -6) {
          show();
        }
      } else {
        userScrollUntil = performance.now() + 450;
      }
    }

    function handleScroll(event) {
      var target = event ? event.target : document;
      if (!isPrimaryScrollTarget(target)) return;
      var key = target === document || target === document.documentElement || target === document.body
        ? document
        : target;
      var currentTop = getScrollTop(target);
      var prevTop = lastScrollTops.has(key) ? lastScrollTops.get(key) : (key === document ? 0 : currentTop);
      var delta = currentTop - prevTop;
      lastScrollTops.set(key, currentTop);

      if (Math.abs(delta) < 1) return;
      if (currentTop <= TOP_PIN_THRESHOLD) {
        show();
        return;
      }
      var isInteractiveScroll =
        performance.now() <= userScrollUntil ||
        (target && target.nodeType === 1 && target.matches(".teleprompter-scroll-pane"));
      if (!isInteractiveScroll) {
        scheduleIdle();
        return;
      }
      if ((delta > 0 && accumDelta < 0) || (delta < 0 && accumDelta > 0)) {
        accumDelta = 0;
      }
      accumDelta += delta;
      if (accumDelta >= DOWN_DELTA_THRESHOLD && currentTop > TOP_PIN_THRESHOLD) {
        hide();
      } else if (accumDelta <= UP_DELTA_THRESHOLD) {
        show();
      }
    }

    if (typeof document !== "undefined") {
      window.addEventListener("wheel", markUserScrollGesture, { passive: true });
      window.addEventListener("touchmove", markUserScrollGesture, { passive: true });
      document.addEventListener("scroll", handleScroll, { capture: true, passive: true });
      document.addEventListener("pointermove", function (event) {
        var nearTop = typeof event.clientY === "number" && event.clientY <= TOP_HOVER_ZONE;
        var inBar = event.target && event.target.closest && event.target.closest(CHROME_SELECTOR);
        if (hidden && nearTop && !inBar) {
          // Keep the compact Sections link under the pointer as it approaches
          // through the reveal zone. Scrolling up still restores the ribbon.
          var dossier = event.target?.closest?.(".research-tab-pane .research-dossier-layout");
          var sections = dossier?.querySelector("[data-section-location]")?.getBoundingClientRect();
          if (sections?.height && sections.top <= TOP_HOVER_ZONE) return;
        }
        if (nearTop || inBar) {
          show();
        }
      }, { passive: true });
      document.addEventListener("pointerdown", function (event) {
        if (event.target && event.target.closest && event.target.closest(CHROME_SELECTOR)) {
          show();
        } else if (
          hidden &&
          event.target && event.target.closest &&
          event.target.closest("#chapters")
        ) {
          show();
        } else {
          scheduleIdle();
        }
      }, { passive: true });
      document.addEventListener("focusin", function (event) {
        if (event.target && event.target.closest && event.target.closest(CHROME_SELECTOR)) {
          show();
        }
      });
      document.addEventListener("keydown", function (event) {
        if (event.key === "Escape" || event.key === "Alt" || event.key === "F6" || (event.ctrlKey || event.metaKey)) {
          show();
        } else {
          scheduleIdle();
        }
      }, true);
      document.addEventListener("lixity:viewchange", show);
      document.addEventListener("lixity:workbench-change", show);
      scheduleIdle();
    }

    window.LixityChrome = {
      show: show,
      reveal: show,
      hide: hide,
      isHidden: function () { return hidden; },
      resetTimer: scheduleIdle,
      refresh: function () { if (hidden && shouldHoldVisible()) applyState(false); }
    };
  })();

  // Shared Project/Pane jump ribbon handler: keeps hidden targets synchronized,
  // collapses labels to icon-only cleanly when text overflows horizontally,
  // scales scroll-margin-top with ribbon geometry, opens collapsed <details>,
  // and moves keyboard focus cleanly without shifting prose.
  (function initPaneRibbons() {
    if (typeof document === "undefined") return;
    var observed = new WeakSet();

    function syncRibbonDensity(targetRibbon) {
      var list = targetRibbon ? [targetRibbon] : Array.from(document.querySelectorAll(".pane-ribbon, .research-pane-navigation"));
      var maxHeight = 0;
      list.forEach(function (ribbon) {
        if (!ribbon || !ribbon.isConnected) return;
        if (typeof ResizeObserver === "function" && !observed.has(ribbon)) {
          observed.add(ribbon);
          new ResizeObserver(function () { syncRibbonDensity(ribbon); }).observe(ribbon);
        }
        if (ribbon.offsetParent === null) return;
        delete ribbon.dataset.ribbonCompact;
        delete ribbon.dataset.ribbonWrap;
        if (ribbon.scrollWidth > ribbon.clientWidth + 1) {
          ribbon.dataset.ribbonCompact = "true";
          if (ribbon.scrollWidth > ribbon.clientWidth + 1) {
            ribbon.dataset.ribbonWrap = "true";
          }
        }
        maxHeight = Math.max(maxHeight, ribbon.getBoundingClientRect().height || 0);
      });
      if (maxHeight > 0 && document.documentElement) {
        document.documentElement.style.setProperty("--pane-ribbon-height", Math.ceil(maxHeight) + "px");
      }
    }

    function syncRibbons() {
      document.querySelectorAll(".pane-ribbon").forEach(function (ribbon) {
        ribbon.querySelectorAll("[data-ribbon-target]").forEach(function (btn) {
          var sel = btn.getAttribute("data-ribbon-target");
          if (!sel || sel === "#controls") {
            btn.hidden = false;
            return;
          }
          var target = document.querySelector(sel);
          if (target) target.setAttribute("data-ribbon-section", "");
          btn.hidden = !target || target.hidden;
        });
      });
      syncRibbonDensity();
    }

    window.LixityRibbonDensity = { sync: syncRibbonDensity };

    document.addEventListener("click", function (event) {
      var btn = event.target && event.target.closest ? event.target.closest(".pane-ribbon [data-ribbon-target]") : null;
      if (!btn) return;
      var ribbon = btn.closest(".pane-ribbon");
      var sel = btn.getAttribute("data-ribbon-target");
      var target = sel ? document.querySelector(sel) : null;
      if (!target) return;
      if (window.LixityChrome && typeof window.LixityChrome.show === "function") {
        window.LixityChrome.show();
      }
      if (target.tagName === "DETAILS") target.open = true;
      if (ribbon) {
        ribbon.querySelectorAll("[aria-current='location']").forEach(function (b) {
          b.removeAttribute("aria-current");
        });
        if (sel !== "#controls") btn.setAttribute("aria-current", "location");
        var ribbonHeight = ribbon.getBoundingClientRect().height || 0;
        if (ribbonHeight > 0 && document.documentElement) {
          document.documentElement.style.setProperty("--pane-ribbon-height", Math.ceil(ribbonHeight) + "px");
        }
      }
      window.LixityComponents.scrollIntoViewSafe(target, { behavior: "smooth", block: "start", inline: "nearest" });
      var focusTarget = sel === "#controls"
        ? target.querySelector(":scope > h2, :scope > summary") || target
        : target.querySelector(":scope > summary, :scope > legend, :scope > h2, :scope > h3, :scope > h4, [tabindex='-1']") || target;
      if (focusTarget) {
        if (!focusTarget.hasAttribute("tabindex") && !focusTarget.matches("a, button, input, select, textarea, summary")) {
          focusTarget.setAttribute("tabindex", "-1");
        }
        focusTarget.focus({ preventScroll: true });
      }
    });

    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", syncRibbons);
    } else {
      syncRibbons();
    }
    window.addEventListener("resize", syncRibbons);
    document.addEventListener("lixity:viewchange", function () {
      window.requestAnimationFrame(syncRibbons);
    });
    document.addEventListener("lixity:workbench-change", function () {
      window.requestAnimationFrame(syncRibbons);
    });
  })();
})();

// Shared diagnostics for the native workspace and standalone reports.
(function () {
  'use strict';
  if (window.LixityLog) return;

  var KEY = 'lixity_debug';
  function debugDefault() {
    if (window.LIXITY_DEBUG) return true;
    return document.querySelector('meta[name="lixity-debug"]')?.content === 'true';
  }
  var isDebug = (function () {
    try {
      var saved = localStorage.getItem(KEY);
      if (saved === '1') return true;
      if (saved === '0') return false;
    } catch (_) { return debugDefault(); }
    return debugDefault();
  })();

  var MAX_BUFFER = 100;
  var buffer = [];

  function sanitizeArg(arg) {
    if (typeof arg === 'string') return arg.replace(/[?#][^\s]*/g, '');
    if (arg && typeof arg === 'object') {
      try { return JSON.stringify(arg).slice(0, 300); } catch (_) { return '[object]'; }
    }
    return String(arg);
  }

  function record(level, args) {
    if (buffer.length >= MAX_BUFFER) buffer.shift();
    var text = args.filter(function (a) { return a !== undefined; }).map(sanitizeArg).join(' ').slice(0, 500);
    buffer.push({ts: new Date().toISOString(), level: level, message: text});
  }

  function write(level, args) {
    record(level, args);
    if (typeof console[level] === 'function') console[level]('[Lixity:' + level + ']', ...args);
  }

  function diagnosticId() {
    try {
      var key = 'lixity_diagnostic_id';
      var id = sessionStorage.getItem(key);
      if (id) return id;
      var bytes = crypto.getRandomValues(new Uint8Array(8));
      id = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
      sessionStorage.setItem(key, id);
      return id;
    } catch (_) { return null; }
  }

  window.LixityLog = {
    isDebug: function () { return isDebug; },
    setDebug: function (enable) {
      isDebug = Boolean(enable);
      try { localStorage.setItem(KEY, isDebug ? '1' : '0'); }
      catch (_) { record('warn', ['Debug setting applies to this page only']); }
    },
    debug: function (...args) { if (isDebug) write('debug', args); },
    info: function (...args) { if (isDebug) write('info', args); },
    perf: function (operation, durationMs, details) {
      if (!isDebug) return;
      write('debug', [operation + ' (' + Number(durationMs).toFixed(1) + 'ms)', details]);
    },
    warn: function (...args) { write('warn', args); },
    error: function (...args) { write('error', args); },
    audioClient: async function (event, correlation) {
      var workspace = document.body?.dataset;
      if (workspace?.readOnly !== 'false' || workspace.speechCapable !== 'true' ||
          !/^\/(?:w\/[a-f0-9]{32}\/)?api$/.test(workspace.api || '') || !/^https?:$/.test(location.protocol)) return;
      var payload = {event: event};
      if (typeof correlation === 'string' && /^[a-f0-9]{16}$/.test(correlation)) payload.diagnostic_id = correlation;
      var endpoint = new URL(workspace.api + '/audio-client-diagnostic', location.origin);
      // WebKit sends Origin: null on a no-referrer POST in same-origin mode.
      // Pin the URL to this origin and use normal CORS mode to preserve Origin.
      try {
        var response = await window.LixityComponents.request(endpoint, {
          method: 'POST', mode: 'cors', credentials: 'same-origin', redirect: 'error', referrerPolicy: 'no-referrer', keepalive: true, silentLog: true,
          headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)
        });
        if (!response.ok) record('warn', ['Audio diagnostic rejected']);
      } catch (_) {
        record('warn', ['Audio diagnostic unavailable']);
      }
    },
    event: function (name, fields) {
      if (!isDebug) return;
      var parts = ['event=' + name];
      var id = diagnosticId();
      if (id) parts.push('id=' + id);
      Object.keys(fields || {}).sort().forEach(function (key) {
        var value = fields[key];
        if (value === null || value === undefined) return;
        parts.push(key + '=' + (typeof value === 'string' && /[\s="]/.test(value) ? JSON.stringify(value) : String(value)));
      });
      write('debug', [parts.join(' ')]);
    },
    api: function (method, url, durationMs, status) {
      if (!isDebug) return;
      var route = String(url).split(/[?#]/, 1)[0];
      var message = method + ' ' + route + ' -> ' + status + ' (' + Number(durationMs).toFixed(1) + 'ms)';
      write(status >= 400 ? 'error' : 'debug', ['API', message]);
    },
    recent: function (limit) {
      if (typeof limit === 'number' && limit >= 0) {
        return limit === 0 ? [] : buffer.slice(-limit);
      }
      return buffer.slice();
    },
    clearRecent: function () {
      buffer.length = 0;
    }
  };
  window.setLixityDebug = window.LixityLog.setDebug;
})();

// Tooltip popups for help terms and measurable values (data-help).
// Logging lives in logging.js; this module only consumes window.LixityLog.
(function () {
  var LixityLog = window.LixityLog || {
    debug: function () {}, info: function () {},
    warn: function () { if (console.warn) console.warn.apply(console, arguments); },
    error: function () { if (console.error) console.error.apply(console, arguments); },
    api: function () {}, event: function () {},
  };

  var tip = document.createElement("div");
  tip.id = "lixity-tooltip";
  tip.className = "tooltip-popup";
  tip.setAttribute("role", "tooltip");
  tip.setAttribute("aria-hidden", "true");
  var heading = document.createElement("strong"), copy = document.createElement("div");
  heading.className = "tooltip-heading";
  // The control already supplies its accessible name; announce only new help.
  heading.setAttribute("aria-hidden", "true");
  copy.className = "tooltip-copy";
  tip.append(heading, copy);
  document.body.appendChild(tip);
  document.body.classList.add("has-js-tooltips");

  var activeEl = null;
  var touchUntil = 0;
  var touchHelp = null;
  var touchFocusEl = null;
  var activatedEl = null;
  var activatedHover = false;
  var activatingAction = false;
  var dismissedHover = null;
  var pointerX = null, pointerY = null;
  var hideTimer = null;
  var showTimer = null, pendingEl = null, warmUntil = 0;
  var pointerHelp = false, pointerOffsetX = 0, pointerOffsetY = 0;
  var textObserver = new MutationObserver(function() { if (activeEl) show(activeEl, pointerHelp); });

  function cancelPending() {
    clearTimeout(showTimer);
    showTimer = null; pendingEl = null;
  }

  var HELP_TRIGGER_SELECTOR = "[data-help], [data-tip], [title], [aria-keyshortcuts]";

  function formatShortcutKey(key) {
    if (!key) return "";
    var k = key.trim().replace(/^Control\+/i, "Ctrl+").replace(/^Meta\+/i, "Cmd+")
      .replace(/(^|\+)Plus$/i, "$1+");
    var lower = k.toLowerCase();
    if (lower === "escape") return "Esc";
    if (lower === "arrowleft") return "←";
    if (lower === "arrowright") return "→";
    if (lower === "arrowup") return "↑";
    if (lower === "arrowdown") return "↓";
    return k;
  }

  function platformShortcuts(shortcut) {
    var keys = shortcut.trim().split(/\s+/);
    var preferred = /Mac/.test(navigator.platform) ? "Meta+" : "Control+";
    var alternative = preferred === "Meta+" ? "Control+" : "Meta+";
    return keys.filter(function(key) {
      return !key.startsWith(alternative) || !keys.includes(preferred + key.slice(alternative.length));
    });
  }

  var SHORTCUT_SUFFIX_RE = /\s*\((Alt\+[A-Za-z0-9]|Shift\+[A-Za-z0-9]|Ctrl\+[A-Za-z0-9]|Strg\+[A-Za-z0-9]|Cmd\+[A-Za-z0-9]|Meta\+[A-Za-z0-9]|Esc|Escape|Enter|Shift\+Enter|P)\)\s*$/i;

  function visibleControlText(el) {
    if (!el || !el.matches("button, a, summary")) return "";
    var labelNode = el.querySelector(".reader-control-label, .editor-tool-label, .teleprompter-btn-label, .pane-ribbon-label");
    if (labelNode) {
      if (labelNode.hidden || getComputedStyle(labelNode).display === "none" || getComputedStyle(labelNode).visibility === "hidden") {
        return "";
      }
      return (labelNode.textContent || "").replace(/\s+/g, " ").trim();
    }
    var parts = [];
    Array.from(el.childNodes).forEach(function(node) {
      if (node.nodeType === 3) {
        parts.push(node.textContent || "");
      } else if (node.nodeType === 1) {
        if (node.hidden || node.getAttribute("aria-hidden") === "true") return;
        var st = getComputedStyle(node);
        if (st.display === "none" || st.visibility === "hidden") return;
        parts.push(node.textContent || "");
      }
    });
    return parts.join(" ").replace(/\s+/g, " ").trim();
  }

  function descriptionIds(el) {
    return (el.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean);
  }

  function normalizeCopy(text) {
    return (text || "").replace(/\s+/g, " ").trim().toLowerCase();
  }

  function matchesDescription(el, text, visibleOnly) {
    var wanted = normalizeCopy(text);
    return descriptionIds(el).some(function(id) {
      if (id === tip.id) return false;
      var note = document.getElementById(id);
      if (!note) return false;
      if (!visibleOnly) return normalizeCopy(note.textContent) === wanted;
      var rect = note.getBoundingClientRect();
      return rect.width > 1 && rect.height > 1 && rect.bottom > 0 && rect.top < innerHeight &&
        rect.right > 0 && rect.left < innerWidth && getComputedStyle(note).visibility === "visible" &&
        !note.closest('[aria-hidden="true"]') && normalizeCopy(note.innerText) === wanted;
    });
  }

  function describeWithTooltip(el, enabled) {
    var ids = descriptionIds(el), present = ids.includes(tip.id);
    if (enabled === present) return;
    if (enabled) ids.push(tip.id);
    else ids = ids.filter(function(id) { return id !== tip.id; });
    if (ids.length) el.setAttribute("aria-describedby", ids.join(" "));
    else el.removeAttribute("aria-describedby");
  }

  function helpText(el) {
    var text = el.getAttribute("data-help") || el.getAttribute("title") || el.getAttribute("data-tip");
    // Suppress the browser's separate title bubble even during dwell.
    if (text && el.hasAttribute("title")) {
      el.setAttribute("data-tip", text); el.removeAttribute("title");
    }
    if (!text && el.hasAttribute("aria-keyshortcuts")) {
      text = el.getAttribute("aria-label") ||
        (el.labels && el.labels.length ? el.labels[0].textContent :
          el.matches("button, a, summary, .help") ? el.textContent : "");
    }
    text = text ? text.trim() : "";
    if (text && !el.hasAttribute("aria-keyshortcuts") && !SHORTCUT_SUFFIX_RE.test(text) &&
        matchesDescription(el, text, true)) return "";
    if (text && el.matches("button, a, summary") && !el.hasAttribute("aria-keyshortcuts") && !SHORTCUT_SUFFIX_RE.test(text)) {
      var visibleText = visibleControlText(el);
      if (visibleText && visibleText.toLowerCase() === text.replace(/\s+/g, " ").toLowerCase()) {
        return "";
      }
    }
    return text;
  }

  function hasPersistentFocus(el) {
    // Standalone touch help focuses its trigger for assistive technology, but
    // that synthetic focus must not pin a later mouse-only explanation.
    return el && el.contains(document.activeElement) &&
      (!touchFocusEl || !el.contains(touchFocusEl));
  }

  function hover(el) {
    if (el === activeEl) {
      clearTimeout(hideTimer);
      if (!pointerHelp) { pointerAnchor(el); updatePos(el); }
      return;
    }
    // A pointer passing over another control must not replace the help that
    // remains associated with the current keyboard focus.
    if (hasPersistentFocus(activeEl)) return;
    if (el === pendingEl || el === activatedEl || el.closest(".pswp")) return;
    if (activeEl) hide();
    cancelPending();
    var text = helpText(el);
    if (!text || !text.trim()) return;
    pendingEl = el;
    // Deliberate first dwell, then quick inspection of neighboring tools.
    showTimer = setTimeout(function() {
      cancelPending();
      if (el.isConnected && el.matches(":hover")) show(el, true);
    }, Date.now() < warmUntil ? 80 : 600);
  }

  function pointerAnchor(el) {
    var rect = el.getBoundingClientRect();
    pointerHelp = true;
    pointerOffsetX = Math.max(0, Math.min(rect.width, (pointerX === null ? rect.left : pointerX) - rect.left));
    pointerOffsetY = Math.max(0, Math.min(rect.height, (pointerY === null ? rect.top : pointerY) - rect.top));
  }

  function show(el, fromPointer) {
    cancelPending();
    if (!el.isConnected || el === activatedEl || el.closest(".pswp")) return;
    clearTimeout(hideTimer);
    var text = helpText(el);
    if (!text || !text.trim()) { if (activeEl === el) hide(); return; }
    textObserver.disconnect();
    var samePointer = fromPointer && pointerHelp && activeEl === el;
    if (activeEl && activeEl !== el) hide();
    activeEl = el;
    tip.classList.remove("visible");
    tip.classList.add("measuring");
    if (fromPointer) { if (!samePointer) pointerAnchor(el); }
    else pointerHelp = false;
    // Keep help in the native dialog's top layer when its control is inside one.
    var host = el.closest('dialog[open], [role="dialog"][aria-modal="true"]:not([hidden])') || document.body;
    if (tip.parentElement !== host) host.appendChild(tip);
    var name = el.getAttribute("aria-label") ||
      (el.labels && el.labels.length ? el.labels[0].textContent :
        el.matches("button, a, summary, .help") ? el.textContent : "");
    name = (name || "").trim();

    var shortcut = el.getAttribute("aria-keyshortcuts") || "";
    var shortcutMatch =
      (text && text.match(SHORTCUT_SUFFIX_RE)) ||
      (name && name.match(SHORTCUT_SUFFIX_RE));
    if (shortcutMatch) {
      if (!shortcut) shortcut = shortcutMatch[1];
      if (text) text = text.replace(shortcutMatch[0], "").trim();
      if (name) name = name.replace(shortcutMatch[0], "").trim();
    }

    var hasShortcut = Boolean(shortcut && shortcut.trim());
    // The popup also labels icon-only controls visually. Their accessible
    // names already carry that copy, while genuine explanations remain linked.
    describeWithTooltip(el, normalizeCopy(text) !== normalizeCopy(name) && !matchesDescription(el, text, false));
    // A measurement's accessible name can include its help followed by an
    // action. Keep the action as the heading and the measurement in the copy.
    var helpPrefix = text + ". ";
    var headingName = name.startsWith(helpPrefix) ? name.slice(helpPrefix.length) : name;
    var showHeading = hasShortcut || (headingName && headingName !== text && headingName.length <= 120);
    heading.replaceChildren();
    heading.hidden = !showHeading;
    if (showHeading) {
      var displayName = (headingName && headingName.length <= 120) ? headingName : (text && text.length <= 60 ? text : "");
      if (displayName) {
        heading.appendChild(document.createTextNode(displayName));
      }
      if (hasShortcut) {
        platformShortcuts(shortcut).forEach(function(combo) {
          if (!combo) return;
          var key = document.createElement("kbd");
          key.textContent = formatShortcutKey(combo);
          heading.appendChild(key);
        });
      }
    }
    if (hasShortcut && name && text && text.trim() === name) {
      copy.textContent = "";
      copy.hidden = true;
    } else {
      copy.textContent = text;
      copy.hidden = !text || !text.trim();
    }
    warmUntil = Date.now() + 1000;
    LixityComponents.measureOverlay(tip, function() { updatePos(el); });
    if (activeEl !== el) return;
    tip.classList.remove("measuring");
    tip.setAttribute("aria-hidden", "false");
    tip.classList.add("visible");
    textObserver.observe(el, {attributes: true,
      attributeFilter: ["title", "data-tip", "data-help", "aria-label", "aria-keyshortcuts"]});
  }

  function hide() {
    cancelPending();
    clearTimeout(hideTimer);
    textObserver.disconnect();
    if (activeEl) {
      warmUntil = Date.now() + 1000;
      describeWithTooltip(activeEl, false);
    }
    activeEl = null;
    pointerHelp = false;
    tip.classList.remove("visible", "measuring");
    tip.setAttribute("aria-hidden", "true");
    tip.style.left = "-9999px";
    tip.style.top = "-9999px";
  }

  function updatePos(el) {
    if (!el || (!tip.classList.contains("visible") && !tip.classList.contains("measuring"))) return;
    var rect = el.getBoundingClientRect();
    if (!el.isConnected || !el.getClientRects().length ||
        getComputedStyle(el).visibility !== "visible" ||
        rect.bottom <= 0 || rect.top >= window.innerHeight ||
        rect.right <= 0 || rect.left >= window.innerWidth) {
      hide();
      return;
    }
    // A trigger can still be inside the viewport after its nested scrollport
    // clips it. Keep help attached only while some of the trigger is visible.
    var visible = {left: 10, right: innerWidth - 10, top: 10, bottom: innerHeight - 10};
    // A backdrop filter or transform makes fixed descendants relative to that
    // ancestor. Convert viewport geometry through the actual containing block.
    var space = LixityComponents.overlaySpace(tip);
    if (space.bounds) {
      visible.left = Math.max(visible.left, space.bounds.left);
      visible.right = Math.min(visible.right, space.bounds.right);
      visible.top = Math.max(visible.top, space.bounds.top);
      visible.bottom = Math.min(visible.bottom, space.bounds.bottom);
    }
    function place(left, top) {
      LixityComponents.placeOverlay(tip, left, top, space);
    }
    var settingsBody = el.closest(".reader-settings-body");
    for (var parent = el.parentElement; parent && parent !== document.body; parent = parent.parentElement) {
      var style = getComputedStyle(parent), box = parent.getBoundingClientRect();
      var clipX = /auto|scroll|hidden|clip/.test(style.overflowX);
      var clipY = /auto|scroll|hidden|clip/.test(style.overflowY);
      var left = box.left + parent.clientLeft, top = box.top + parent.clientTop;
      if ((clipX && (rect.right <= left || rect.left >= left + parent.clientWidth)) ||
          (clipY && (rect.bottom <= top || rect.top >= top + parent.clientHeight))) {
        hide(); return;
      }
      // The fixed popup may sit outside the reader toolbar's bounded scrollport.
      // Only its trigger must remain visible inside those compact controls.
      if (parent.matches(".manuscript-reader-controls, .workspace-shell")) continue;
      // Keep help within the dialog's width even when the viewport is its
      // fixed containing block. Short dialogs can use vertical viewport room.
      var dialogBoundary = parent.matches("dialog[open]");
      if (dialogBoundary || (clipX && parent.scrollWidth > parent.clientWidth)) {
        visible.left = Math.max(visible.left, left);
        visible.right = Math.min(visible.right, left + parent.clientWidth);
      }
      if (clipY && parent.scrollHeight > parent.clientHeight) {
        visible.top = Math.max(visible.top, top);
        visible.bottom = Math.min(visible.bottom, top + parent.clientHeight);
      }
      // A fixed settings popover escapes the reader toolbar's overflow.
      if (parent === settingsBody && style.position === "fixed") break;
    }
    var anchorTop = rect.top, anchorBottom = rect.bottom;
    if (el.matches("input, select, textarea")) {
      // Keep a field and its immediate actions available while its help owns
      // focus. A popup covering Apply would otherwise prevent leaving the field.
      var field = el.closest(".setting-field, .form-group, .form-row") || el.closest("label");
      if (field) {
        var fieldBox = field.getBoundingClientRect();
        anchorTop = fieldBox.top; anchorBottom = fieldBox.bottom;
        for (var action = field.nextElementSibling; action &&
            action.matches("button, .row, .settings-actions, .form-actions"); action = action.nextElementSibling) {
          if (!action.getClientRects().length) continue;
          var actionBox = action.getBoundingClientRect();
          anchorTop = Math.min(anchorTop, actionBox.top);
          anchorBottom = Math.max(anchorBottom, actionBox.bottom);
        }
      }
    }
    if (pointerHelp && rect.height > 60) {
      // For tall elements (paragraphs, full cards), stay beside the dwell point while clearing the line.
      anchorTop = Math.max(rect.top, rect.top + pointerOffsetY - 14);
      anchorBottom = Math.min(rect.bottom, rect.top + pointerOffsetY + 16);
    }
    var toolbarSelector = LixityComponents.TOOLBAR_SELECTOR;
    // Settings controls live in their own bounded popover. The underlying
    // reader toolbar should not take up the popover's available help space.
    var toolbar = settingsBody ? null : el.closest(toolbarSelector);
    if (toolbar && !pointerHelp) {
      var bar = toolbar.getBoundingClientRect();
      anchorTop = bar.top; anchorBottom = bar.bottom;
      // Wrapped actions and their adjacent search row form one control area.
      // A popup below only its trigger would cover the next row's buttons.
      var toolbarScope = toolbar.closest(".view-pane") || toolbar.parentElement;
      Array.from(toolbarScope.querySelectorAll(toolbarSelector)).forEach(function(sibling) {
        if (!sibling.matches(toolbarSelector) || !sibling.getClientRects().length) return;
        var bounds = sibling.getBoundingClientRect();
        if (bounds.right > bar.left && bounds.left < bar.right &&
            bounds.top <= anchorBottom + 16 && bounds.bottom >= anchorTop - 16) {
          anchorTop = Math.min(anchorTop, bounds.top);
          anchorBottom = Math.max(anchorBottom, bounds.bottom);
        }
      });
      anchorTop = Math.max(anchorTop, visible.top);
      anchorBottom = Math.min(anchorBottom, visible.bottom);
    }
    var destinations = el.closest(".view-navigation");
    if (destinations) {
      var navBounds = destinations.getBoundingClientRect();
      anchorTop = Math.max(navBounds.top, visible.top);
      anchorBottom = Math.min(navBounds.bottom, visible.bottom);
    }
    // Measure without a previous placement narrowing the fixed box. Prefer the
    // space below help so it does not cover the navigation preceding a form.
    place(visible.left, visible.top);
    tip.style.maxHeight = "";
    tip.style.maxWidth = "";
    var naturalW = Math.ceil(tip.getBoundingClientRect().width);
    tip.style.maxWidth = Math.min(naturalW, Math.max(0, visible.right - visible.left)) + "px";
    var tipW = Math.ceil(tip.getBoundingClientRect().width);
    var tipH = Math.ceil(tip.getBoundingClientRect().height);
    var below = Math.max(0, visible.bottom - anchorBottom - 8);
    var above = Math.max(0, anchorTop - visible.top - 8);
    if (Math.max(below, above) < 16) { hide(); return; }
    var useBelow = (el.matches("summary") && el.parentElement && el.parentElement.open && above >= Math.min(tipH, 120))
      ? false
      : (below >= Math.min(tipH, 160) || below >= above);
    var available = useBelow ? below : above;
    // Long explanations scroll on their chosen side rather than being clamped
    // across the trigger (which also made touch dismissal unreachable).
    tip.style.maxHeight = available + "px";
    tipH = tip.offsetHeight;
    var shell = el.closest(".workspace-shell");
    var shellRight = shell && shell.getBoundingClientRect().right;
    if (shell && shellRight + tipW + 16 < innerWidth) {
      place(shellRight + 10, Math.max(10, Math.min(innerHeight - tipH - 10, rect.top + (rect.height - tipH) / 2)));
      return;
    }
    var left = rect.left + (pointerHelp ? pointerOffsetX + 12 : 0);
    left = Math.max(visible.left, Math.min(visible.right - tipW, left));
    var top = useBelow ? anchorBottom + 6 : anchorTop - tipH - 6;
    place(left, top);
  }

  document.addEventListener("mouseout", function (e) {
    if (Date.now() < touchUntil) return;
    if (dismissedHover && dismissedHover.contains(e.target) && !dismissedHover.contains(e.relatedTarget)) {
      dismissedHover = null;
    }
    var el = e.target.closest(HELP_TRIGGER_SELECTOR);
    if (el && el === pendingEl && !el.contains(e.relatedTarget)) cancelPending();
    if (el && el === activeEl && !el.contains(e.relatedTarget) && !tip.contains(e.relatedTarget)) {
      // Reflow can emit departures from inactive help. One owned timer must
      // never outlive a later explicit touch or keyboard explanation.
      clearTimeout(hideTimer);
      hideTimer = setTimeout(function() {
        if (activeEl === el && !hasPersistentFocus(el)) hide();
      }, 160);
    }
  }, { passive: true });
  tip.addEventListener("mouseenter", function() { clearTimeout(hideTimer); });
  tip.addEventListener("mouseleave", function(e) {
    if (activeEl && !activeEl.contains(e.relatedTarget) &&
        !hasPersistentFocus(activeEl)) hide();
  });

  document.addEventListener("focusin", function(e) {
    if ((activatingAction || document.body.hasAttribute("data-restoring-reader-focus")) && dismissAction(e.target)) return;
    // Opening a panel can transfer focus after the click has completed.
    // Leave its first line clear until the user actually points at Close.
    if (e.target.matches(".ctl-dismiss")) {
      var dialog = e.target.closest('dialog, [role="dialog"]');
      var entering = dialog && !dialog.contains(e.relatedTarget);
      if ((entering || !e.target.matches(":focus-visible")) && dismissAction(e.target)) return;
    }
    var el = e.target.closest(HELP_TRIGGER_SELECTOR);
    if (Date.now() >= touchUntil) touchFocusEl = null;
    // Touch can restore button focus without requesting another explanation.
    if (el && (Date.now() >= touchUntil || e.target.matches(":focus-visible"))) show(el);
  });
  document.addEventListener("focusout", function(e) {
    if (touchFocusEl && touchFocusEl.contains(e.target)) touchFocusEl = null;
    if (activatedEl && activatedEl.contains(e.target)) activatedEl = null;
    // Hover and keyboard focus are independent owners of the same help.
    // Keep it open while a real pointer remains over the trigger or popup.
    if (activeEl && Date.now() >= touchUntil &&
        (activeEl.matches(":hover") || tip.matches(":hover"))) return;
    hide();
  });
  document.addEventListener("pointermove", function(e) {
    var moved = pointerX !== e.clientX || pointerY !== e.clientY;
    pointerX = e.clientX; pointerY = e.clientY;
    // Reflow can put new metadata under a stationary pointer. Only physical
    // movement requests hover help; focus and explicit touch keep their owners.
    if (!moved || e.pointerType === "touch" || Date.now() < touchUntil ||
        activatedEl && activatedHover && activatedEl.contains(e.target)) return;
    if (dismissedHover && !dismissedHover.contains(e.target)) dismissedHover = null;
    if (dismissedHover && dismissedHover.contains(e.target)) return;
    activatedEl = null;
    var el = e.target.closest(HELP_TRIGGER_SELECTOR);
    if (el && !el.closest(".tooltip-popup")) hover(el);
    else if (!el && !tip.contains(e.target)) cancelPending();
  }, {passive: true});

  function isActionControl(target) {
    if (!target || !target.closest) return false;
    var action = target.closest("button, a, summary, [role=button], input[type=button], input[type=submit], input[type=checkbox], input[type=radio], select, label[for], label:has(input, select)");
    var trigger = target.closest(HELP_TRIGGER_SELECTOR);
    if (!action) return false;
    if (trigger && trigger.matches(".help[data-help]") && !trigger.closest("button, a")) return false;
    return true;
  }

  function dismissAction(target) {
    if (!isActionControl(target)) return false;
    var trigger = target.closest(HELP_TRIGGER_SELECTOR);
    if (!trigger) return false;
    activatedEl = trigger;
    activatedHover = trigger.matches(":hover");
    hide();
    return true;
  }

  document.addEventListener("pointerdown", function(e) {
    cancelPending();
    pointerX = e.clientX; pointerY = e.clientY;
    if (activatedEl && !activatedEl.contains(e.target)) activatedEl = null;
    if (isActionControl(e.target)) {
      activatingAction = true;
      setTimeout(function() { activatingAction = false; }, 0);
    }
    dismissAction(e.target);
    if (e.pointerType === "touch") {
      touchUntil = Date.now() + 1000;
      touchFocusEl = e.target.closest(HELP_TRIGGER_SELECTOR);
    }
    var el = e.target.closest(".help[data-help]");
    if (e.pointerType === "touch" && el && !el.closest("button, a")) {
      touchHelp = el;
      var wasOpen = activeEl === el;
      e.preventDefault();
      el.focus({preventScroll: true});
      if (wasOpen) hide();
      else show(el);
    } else if (!e.target.closest(HELP_TRIGGER_SELECTOR + ", .tooltip-popup")) {
      hide();
    }
  });
  document.addEventListener("click", function(e) {
    if (touchHelp && Date.now() < touchUntil && touchHelp.contains(e.target)) {
      e.preventDefault();
      e.stopPropagation();
    }
    activatingAction = isActionControl(e.target);
    if (activatingAction) setTimeout(function() { activatingAction = false; }, 0);
    dismissAction(e.target);
    touchHelp = null;
  }, true);
  document.addEventListener("click", function() {
    activatingAction = false;
  });

  document.addEventListener("close", function(e) {
    if (activeEl && e.target.contains(activeEl)) hide();
  }, true);
  document.addEventListener("toggle", function(e) {
    if (e.target && e.target.tagName === "DETAILS" && activeEl && e.target.contains(activeEl)) {
      if (!e.target.open || (activeEl.parentElement === e.target && activeEl.tagName === "SUMMARY")) hide();
    }
  }, true);
  document.addEventListener("lixity:viewchange", hide);
  document.addEventListener("lixity:workbench-change", hide);

  var posTicking = false;
  function scheduleUpdatePos() {
    if (!posTicking && activeEl) {
      posTicking = true;
      requestAnimationFrame(function () {
        posTicking = false;
        if (activeEl) updatePos(activeEl);
      });
    }
  }

  document.addEventListener("scroll", function(event) {
    if (event.target !== tip && !tip.contains(event.target)) {
      cancelPending();
      if (activeEl) {
        if (pointerHelp && !activeEl.matches(":hover") && !tip.matches(":hover")) { hide(); return; }
        updatePos(activeEl);
      }
    }
  }, { passive: true, capture: true });
  window.addEventListener("resize", function() { cancelPending(); scheduleUpdatePos(); }, { passive: true });
  window.addEventListener("blur", hide);

  // Handle help before the reader's capture-phase Escape shortcuts.
  // Help must not cover prose or form content while the user is entering text.
  document.addEventListener("input", function(e) {
    if (e.target.matches('textarea, input[type="search"], input[type="text"], input:not([type])') && (activeEl === e.target || pendingEl === e.target)) hide();
  });
  document.addEventListener("keydown", function (e) {
    if (touchFocusEl && touchFocusEl.contains(e.target)) touchFocusEl = null;
    if (e.key === "Enter" || e.key === " ") {
      activatingAction = isActionControl(e.target);
      if (activatingAction) setTimeout(function() { activatingAction = false; }, 0);
      dismissAction(e.target);
    }
    if (e.key === "Escape" && (activeEl || pendingEl)) {
      var visibleHelp = Boolean(activeEl);
      var helpOwnsFocus = visibleHelp && (activeEl.contains(e.target) || tip.contains(e.target) ||
        e.target === document.body || e.target === document.documentElement);
      // Search fields and explicit dialog actions keep their Escape shortcut
      // while the focused hint also closes.
      var escapeAction = e.target.closest('button[aria-keyshortcuts~="Escape"], input[aria-keyshortcuts~="Escape"]');
      if (escapeAction && (escapeAction.matches("input") || escapeAction.closest('dialog, [role="dialog"]'))) helpOwnsFocus = false;
      // Transient menus own dismissal; their focused action help closes with them.
      if (e.target.closest('[role="menu"]')) helpOwnsFocus = false;
      // A dismissed hover must not reappear on small movements within the
      // same trigger. Leaving and returning can request it again.
      if (activeEl && activeEl.matches(":hover")) dismissedHover = activeEl;
      if (helpOwnsFocus) e.preventDefault();
      // A hovered hint must not steal Escape from an unrelated focused control.
      // Focused help is the innermost layer when the control has no override.
      if (helpOwnsFocus) e.stopImmediatePropagation();
      hide();
    } else if ((e.key === "Enter" || e.key === " ") &&
        e.target.matches(".help[data-help]") && !e.target.closest("button, a")) {
      e.preventDefault();
      if (activeEl === e.target) hide();
      else show(e.target);
    }
  }, true);
  document.addEventListener("keyup", function(e) {
    // Closing a menu can restore focus to its help-bearing opener during
    // keydown. The same Escape must not leave a new hint over that control.
    if (e.key === "Escape") hide();
  });
})();

// Native editorial workflows progressively reveal existing, stateful panels.
(function() {
  "use strict";
  var host = document.querySelector('#analysis-outline-document[data-guided-analysis="1"]');
  var controls = host && host.querySelector('[data-analysis-workflows]');
  var panels = host && host.querySelector('#manuscript-analysis-panels');
  if (!controls || !panels) return;
  var landingButton = controls.querySelector('#analysis-measurements-tab');
  var nextPassage = host.querySelector('#analysis-next-passage');
  var entries = Array.from(controls.querySelectorAll('[data-analysis-workflow]'));
  var choices = Array.from(controls.querySelectorAll('[data-analysis-section-target]'));
  var chooser = controls.querySelector('.analysis-workflow-sections');
  var byId = new Map(Array.from(panels.children, function(panel) { return [panel.id, panel]; }));
  var landing = byId.get("analysis-measurements");
  if (!landing || !landingButton) return;
  var workflowByPanel = new Map([[landing, null]]);
  var firstByWorkflow = new Map();
  choices.forEach(function(choice) {
    var section = byId.get(choice.dataset.analysisSectionTarget);
    var workflow = choice.dataset.analysisSectionWorkflow;
    if (!section) return;
    workflowByPanel.set(section, workflow);
    if (!firstByWorkflow.has(workflow)) firstByWorkflow.set(workflow, section);
  });
  // Leave the readable document and its direct links in place if the chooser
  // cannot address all of its advertised sections.
  if (choices.some(function(choice) { return !byId.has(choice.dataset.analysisSectionTarget); }) ||
      entries.some(function(entry) { return !firstByWorkflow.has(entry.dataset.analysisWorkflow); })) return;
  var remembered = new Map();
  var current = null;
  function major(target) {
    if (!target || target === panels || !panels.contains(target)) return null;
    while (target.parentElement !== panels) target = target.parentElement;
    return workflowByPanel.has(target) ? target : null;
  }
  function select(workflow, target) {
    target = target || remembered.get(workflow) || firstByWorkflow.get(workflow);
    if (!target || !workflowByPanel.has(target)) return;
    current = workflow;
    if (workflow) remembered.set(workflow, target);
    workflowByPanel.forEach(function(_, section) { section.hidden = section !== target; });
    landingButton.setAttribute('aria-pressed', String(target === landing));
    if (nextPassage) nextPassage.hidden = target !== landing;
    entries.forEach(function(entry) { entry.setAttribute('aria-pressed', String(entry.dataset.analysisWorkflow === current)); });
    choices.forEach(function(choice) {
      choice.hidden = choice.dataset.analysisSectionWorkflow !== current;
      choice.setAttribute('aria-pressed', String(choice.dataset.analysisSectionTarget === target.id));
    });
    if (chooser) chooser.hidden = !current;
    document.dispatchEvent(new CustomEvent('lixity:analysisworkflow', {
      detail: {workflow: current, section: target.id}
    }));
  }
  function reveal(target) {
    var section = major(target);
    if (section && section.hidden) select(workflowByPanel.get(section), section);
    return Boolean(section);
  }
  var measurementOrigin = null;
  var surfaceLabel = document.querySelector("#workbench-overview-toolbar .workbench-surface-label");
  var returnButton = document.createElement("button");
  returnButton.type = "button";
  returnButton.id = "analysis-measurement-return";
  returnButton.className = "ctl";
  returnButton.textContent = "← " + uiLabel("analysis_measurements");
  returnButton.hidden = true;
  if (surfaceLabel) surfaceLabel.after(returnButton);
  function rememberMeasurement(tile) {
    var table = document.querySelector("#heatmap table.measurement-column");
    if (table) table.classList.remove("measurement-column");
    measurementOrigin = tile;
    returnButton.hidden = !tile;
    if (surfaceLabel) surfaceLabel.hidden = Boolean(tile);
  }
  function openMeasurement(tile, target) {
    if (!landing.contains(tile) || !major(target)) return false;
    rememberMeasurement(tile);
    var column = target.matches("#heatmap th");
    if (column) target.closest("table").classList.add("measurement-column");
    scrollAndFlash(target, {analysisVisible: true, behavior: "instant"});
    if (column) {
      var wrap = target.closest(".heatmap-wrap");
      wrap.scrollLeft += target.getBoundingClientRect().right - wrap.getBoundingClientRect().right + 1;
      setPassageScrollMargin(wrap);
      wrap.scrollIntoView({behavior: "instant", block: "start"});
    }
    var focus = target.querySelector(":scope > h2, :scope > h3") || target;
    if (!focus.hasAttribute("tabindex")) focus.tabIndex = -1;
    focus.focus({preventScroll: true});
    return true;
  }
  function openReport(target) {
    if (!workflowByPanel.has(target)) return;
    scrollAndFlash(target, {analysisVisible: true});
    var heading = target.querySelector(":scope > summary, :scope > h2, :scope > header h2") ||
      document.getElementById(target.getAttribute("aria-labelledby")) || target;
    if (!heading.matches("summary, [tabindex]")) heading.tabIndex = -1;
    heading.focus({preventScroll: true});
  }
  function returnToMeasurements() {
    select(null, landing);
    var origin = measurementOrigin;
    rememberMeasurement(null);
    if (origin && origin.isConnected) {
      scrollAndFlash(origin, {behavior: "instant", block: "center"});
      origin.focus({preventScroll: true});
    } else openReport(landing);
  }
  landingButton.addEventListener("click", returnToMeasurements);
  returnButton.addEventListener("click", returnToMeasurements);
  controls.addEventListener('click', function(event) {
    var entry = event.target.closest('[data-analysis-workflow]');
    if (entry) {
      var workflow = entry.dataset.analysisWorkflow;
      openReport(remembered.get(workflow) || firstByWorkflow.get(workflow));
      return;
    }
    var choice = event.target.closest('[data-analysis-section-target]');
    if (choice) openReport(byId.get(choice.dataset.analysisSectionTarget));
  });
  function hashTarget() {
    var id;
    try { id = decodeURIComponent(location.hash.slice(1)); } catch (_) { return null; }
    return id ? document.getElementById(id) : null;
  }
  function showSections(event) {
    event.preventDefault();
    var entry = entries.find(function(button) { return button.dataset.analysisWorkflow === current; }) || landingButton;
    entry.focus({preventScroll: true});
    if (typeof scrollAndFlash === "function") scrollAndFlash(entry, {behavior: "instant"});
  }
  var sectionsLink = document.getElementById("workbench-overview-sections");
  if (sectionsLink) sectionsLink.addEventListener("click", showSections);
  document.body.classList.add("has-guided-analysis");
  window.LixityAnalysisNavigation = {
    reveal: reveal,
    openMeasurement: openMeasurement,
    showMeasurements: function() { rememberMeasurement(null); select(null, landing); }
  };
  window.addEventListener('hashchange', function() { reveal(hashTarget()); });
  var linkedSection = major(hashTarget());
  select(linkedSection ? workflowByPanel.get(linkedSection) : null, linkedSection || landing);
})();

// Native disclosures retain their DOM (including unsaved form values).
function revealDisclosures(target) {
  for (var parent = target && target.parentElement; parent; parent = parent.parentElement) {
    if (parent.tagName === "DETAILS") parent.open = true;
  }
}

function collapseDisclosure(disclosure) {
  if (!disclosure || disclosure.tagName !== "DETAILS") return;
  disclosure.open = false;
  var summary = disclosure.querySelector(":scope > summary");
  if (summary) summary.focus({preventScroll: true});
  if (summary && summary.getBoundingClientRect().top < 0) summary.scrollIntoView({block: "nearest"});
}

document.addEventListener("click", function(event) {
  var close = event.target.closest("[data-close-disclosure]");
  if (close) collapseDisclosure(document.getElementById(close.dataset.closeDisclosure));
});

document.addEventListener("keydown", function(event) {
  if (event.key !== "Escape" || event.defaultPrevented || event.isComposing) return;
  // Let selects and temporary overlays manage their own Escape behavior.
  if (event.target.closest("select, #set-hidden-words, #set-starter-words, [role=dialog], dialog, [role=listbox]")) return;
  var disclosure = event.target.closest("details[open]");
  if (!disclosure) return;
  event.preventDefault();
  collapseDisclosure(disclosure);
});

// Analysis interactions: paragraph open/close, jump-and-flash,
// style tabs and keyboard handling (extracted from dashboard.js).
function highlightCell(cell, on) {
  var table = cell.closest("table");
  if (!table) return;
  var row = cell.parentElement;
  var index = Array.prototype.indexOf.call(row.children, cell);
  row.querySelectorAll("td.z").forEach(function (td) {
    if (td === cell || index < 1) td.classList.toggle("hl", on);
  });
  if (index < 1) return;
  table.querySelectorAll("tbody tr").forEach(function (tr) {
    var td = tr.children[index];
    if (td) td.classList.toggle("hl", on);
  });
}

document.addEventListener("mouseover", function (event) {
  var cell = event.target.closest ? event.target.closest("td.z[data-chapter]") : null;
  if (cell) highlightCell(cell, true);
}, { passive: true });

document.addEventListener("mouseout", function (event) {
  var cell = event.target.closest ? event.target.closest("td.z[data-chapter]") : null;
  if (cell) highlightCell(cell, false);
}, { passive: true });

var passageMotionPreference = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)");
function revealChapter(node) {
  var chapter = node && node.closest ? node.closest(".chapter.collapsed") : null;
  if (!chapter) return;
  var toggle = chapter.querySelector("[data-chapter-toggle]");
  if (toggle) toggleChapter(toggle, true);
}

function toggleChapter(toggle, expand) {
  var chapter = toggle.closest(".chapter");
  if (!chapter) return;
  var collapsed = expand === undefined ? !chapter.classList.contains("collapsed") : !expand;
  chapter.classList.toggle("collapsed", collapsed);
  toggle.setAttribute("aria-expanded", collapsed ? "false" : "true");
}

function passageScrollContainers(target) {
  var containers = [];
  for (var parent = target.parentElement; parent; parent = parent.parentElement) {
    var style = getComputedStyle(parent);
    if (/(auto|scroll|hidden)/.test(style.overflowY + style.overflowX) &&
        (parent.scrollHeight > parent.clientHeight || parent.scrollWidth > parent.clientWidth)) containers.push(parent);
  }
  return containers;
}

var passageArrival = null;

function cancelPassageArrival(stopScroll) {
  var arrival = passageArrival;
  if (!arrival) return;
  passageArrival = null;
  if (arrival.timed) clearTimeout(arrival.frame);
  else cancelAnimationFrame(arrival.frame);
  clearTimeout(arrival.timer);
  arrival.target.classList.remove("flash");
  if (arrival.prose && window.LixityMotion) window.LixityMotion.passage(null);
  if (!stopScroll || !arrival.smooth || !arrival.frame) return;
  // Stop browser-owned smooth scrolling at the current position. Incoming
  // wheel/touch/key defaults can then move the same viewport naturally.
  arrival.containers.forEach(function(container) {
    if (container.isConnected && container !== document.scrollingElement) {
      container.scrollTo({top: container.scrollTop, left: container.scrollLeft, behavior: "instant"});
    }
  });
  window.scrollTo({top: window.scrollY, left: window.scrollX, behavior: "instant"});
}

function interruptPassageArrival() {
  if (passageArrival && passageArrival.frame) cancelPassageArrival(true);
}

window.addEventListener("wheel", interruptPassageArrival, {capture: true, passive: true});
window.addEventListener("touchmove", interruptPassageArrival, {capture: true, passive: true});
document.addEventListener("keydown", function(event) {
  if (event.defaultPrevented || event.isComposing || event.altKey || event.ctrlKey || event.metaKey) return;
  if (!["ArrowUp", "ArrowDown", "PageUp", "PageDown", "Home", "End", " "].includes(event.key)) return;
  if (event.target.closest?.("input, textarea, select, [contenteditable], [role=listbox], [role=tablist]")) return;
  if (event.key === " " && event.target.closest?.("button, summary, [role=button]")) return;
  interruptPassageArrival();
});
document.addEventListener("lixity:viewchange", function() {
  var pane = passageArrival && passageArrival.target.closest(".view-pane");
  if (pane && !pane.classList.contains("active")) cancelPassageArrival(true);
});
if (passageMotionPreference) passageMotionPreference.addEventListener("change", function(event) {
  if (event.matches && passageArrival && passageArrival.smooth) interruptPassageArrival();
});

function flashOnArrival(target, smooth, realign) {
  // A window scrollend can precede its nested scrollports. Observe the actual
  // destination and all scrolling ancestors, including layout changes.
  cancelPassageArrival(true);
  // Cancel the incidental view-return cue before a destination starts settling.
  if (window.LixityMotion) window.LixityMotion.passage(null);
  if (!target || !target.isConnected) return;
  target.classList.remove("flash");
  var containers = passageScrollContainers(target);
  // An instant manuscript jump may need several layout passes as skipped
  // chapters become measurable. Keep settling if WebKit defers repainting.
  var timed = !smooth && Boolean(realign && target.closest("#chapters"));
  var arrival = {target: target, frame: 0, timer: 0, prose: false, smooth: smooth, timed: timed, containers: containers};
  passageArrival = arrival;
  var previous = null;
  var started = performance.now(), stableSince = started;
  function schedule() {
    arrival.frame = timed ? setTimeout(function() { watch(performance.now()); }, 50) : requestAnimationFrame(watch);
  }
  function watch(now) {
    if (passageArrival !== arrival) return;
    if (!target.isConnected || !target.getClientRects().length) { passageArrival = null; return; }
    var rect = target.getBoundingClientRect();
    var position = [rect.top, rect.left, rect.width, rect.height, window.scrollX, window.scrollY];
    var top = 0, bottom = innerHeight, left = 0, right = innerWidth;
    containers.forEach(function(container) {
      position.push(container.scrollTop, container.scrollLeft);
      var bounds = container.getBoundingClientRect();
      top = Math.max(top, bounds.top + container.clientTop);
      bottom = Math.min(bottom, bounds.top + container.clientTop + container.clientHeight);
      left = Math.max(left, bounds.left + container.clientLeft);
      right = Math.min(right, bounds.left + container.clientLeft + container.clientWidth);
    });
    if (!previous || position.some(function(value, index) { return Math.abs(value - previous[index]) > .5; })) stableSince = now;
    previous = position;
    var visible = rect.bottom > top && rect.top < bottom && rect.right > left && rect.left < right;
    if (now - stableSince >= 100 && realign && now - started < 5000) {
      // Re-read the destination after each instant correction. Its position
      // can change again when the next set of preceding chapters lays out.
      var retry = realign;
      if (!timed) realign = null;
      if (retry(rect, visible)) {
        previous = null;
        stableSince = now;
        schedule();
        return;
      }
      realign = null;
    }
    if (visible && now - stableSince >= 100) {
      arrival.frame = 0;
      target.classList.add("flash");
      var motionTarget = target.matches("#chapters .ptext") ? target : target.closest("#chapters .ptext");
      arrival.prose = Boolean(motionTarget && document.body.classList.contains("manuscript-reading"));
      if (arrival.prose && window.LixityMotion) window.LixityMotion.passage(motionTarget);
      arrival.timer = setTimeout(function() {
        target.classList.remove("flash");
        if (passageArrival === arrival) passageArrival = null;
      }, 1600);
      return;
    }
    // Hidden or interrupted destinations must not announce a stale arrival.
    if (now - started >= 5000) { passageArrival = null; return; }
    schedule();
  }
  schedule();
}

function rememberPassageLocation(target) {
  // Replace an obsolete overview hash without scheduling another hash journey.
  try {
    history.replaceState(null, "", location.pathname + location.search + (target && target.id ? "#" + encodeURIComponent(target.id) : ""));
  } catch (_) { /* Navigation still works when history changes are restricted. */ }
}

function rememberReviewLink(link) {
  if (!link) return;
  window.LixityReadingThread?.rememberCue({
    label: "reading_back_" + link.closest("section.panel").id,
    valid: function() {
      var state = window.LixityWorkbench.state();
      return link.isConnected && state.view === "analysis" && state.surface === "document";
    },
    restore: function() {
      rememberPassageLocation(link.closest("section.panel"));
      scrollAndFlash(link, {behavior: "instant", block: "center"});
      link.focus({preventScroll: true});
    }
  });
}

function scrollAndFlash(target, options) {
  if (!target) return;
  options = options || {};
  cancelPassageArrival(true);
  if (window.LixityReader) window.LixityReader.leavePassage(target);
  var focused = document.activeElement;
  var leavingOverview = target.closest("#chapters") && window.LixityWorkbench &&
    window.LixityWorkbench.state().surface === "overview";
  var returnFocus = leavingOverview && focused &&
    focused.closest("#manuscript-analysis-panels, #analysis-review, #analysis-sections");
  var sceneDrill = focused && target.closest(".scene-detail") && focused.matches("#scenes a[data-jump]") &&
    focused.getAttribute("data-jump") === "#" + target.id;
  var view = target.closest(".view-pane");
  if (view && !view.classList.contains("active")) switchActiveView(view.dataset.viewPane);
  if (target.closest("#manuscript-analysis-panels, #analysis-review, #analysis-sections")) {
    if (window.LixityReader) window.LixityReader.openOverview();
    else if (window.LixityWorkbench) window.LixityWorkbench.dispatch({type:"surface", value:"overview"});
  }
  if (target.closest("#chapters") && window.LixityWorkbench &&
      (window.LixityWorkbench.state().surface !== "document" || options.analysisVisible !== undefined || options.contextTool !== undefined)) {
    window.LixityWorkbench.dispatch({
      type: "surface",
      value: "document",
      analysisVisible: options.analysisVisible,
      contextTool: options.contextTool
    });
  }
  rememberReviewLink(options.reviewLink);
  if (target.closest("#chapters") && typeof revealPassageScope === "function") revealPassageScope(target);
  if (window.LixityReader && window.LixityReader.cancelRestore) window.LixityReader.cancelRestore();
  if (window.LixityAnalysisNavigation) window.LixityAnalysisNavigation.reveal(target);
  revealStyleTarget(target);
  revealDisclosures(target);
  revealChapter(target);
  // Scene drills continue inside their disclosures; manuscript drills leave
  // their hidden overview source. Other callers retain their focus owner.
  if ((sceneDrill || (returnFocus && !focused.getClientRects().length)) &&
      (document.activeElement === focused || document.activeElement === document.body)) {
    if (target.tabIndex < 0) target.tabIndex = -1;
    target.focus({preventScroll: true});
  }
  setPassageScrollMargin(target);
  var behavior = options.behavior || "smooth", distant = false;
  if (target.closest(".live-workspace #chapters > .chapter")) {
    // Offscreen chapters use estimated heights. A long smooth scroll can keep
    // its original offset after those chapters lay out, overshooting the target.
    var bounds = target.getBoundingClientRect();
    distant = bounds.top > 2 * innerHeight || bounds.bottom < -innerHeight;
  }
  if (passageMotionPreference?.matches || (distant && behavior === "smooth")) behavior = "instant";
  var block = options.block || "start";
  // A tall passage cannot fit below sticky controls. "nearest" may align its
  // bottom and hide its beginning underneath them; preserve the reading start.
  if ((block === "nearest" || block === "center") && target.closest("#chapters") &&
      target.getBoundingClientRect().height > innerHeight - parseFloat(target.style.scrollMarginTop)) block = "start";
  if (window.LixityComponents && typeof window.LixityComponents.scrollIntoViewSafe === "function") {
    window.LixityComponents.scrollIntoViewSafe(target, { behavior: behavior, block: block });
  } else {
    target.scrollIntoView({ behavior: behavior, block: block, inline: "nearest" });
  }
  if (typeof scheduleOutlierNavigation === "function") scheduleOutlierNavigation();
  flashOnArrival(target, behavior === "smooth", target.closest("#chapters, .lt-inline") && function(rect, visible) {
    setPassageScrollMargin(target);
    var margin = parseFloat(target.style.scrollMarginTop);
    if (visible && rect.top >= margin - 1 &&
        (block !== "center" || rect.bottom <= innerHeight || rect.height > innerHeight - margin)) return false;
    var before = window.scrollY;
    target.scrollIntoView({behavior: "instant", block: block, inline: "nearest"});
    return Math.abs(window.scrollY - before) > .5 || Math.abs(target.getBoundingClientRect().top - rect.top) > .5;
  });
}

var PASSAGE_SCROLL_GAP = 12;

function readingViewportTop() {
  var bottom = 0;
  document.querySelectorAll("#workbench-thread, #manuscript-reader-controls, #view-pane-analysis .toolbar").forEach(function(bar) {
    if (!bar.getClientRects().length || getComputedStyle(bar).position !== "sticky") return;
    var bounds = bar.getBoundingClientRect();
    if (bounds.top < innerHeight) bottom = Math.max(bottom, bounds.bottom);
  });
  return bottom;
}

function setPassageScrollMargin(target) {
  var bars = document.querySelectorAll("#workbench-thread, #manuscript-reader-controls, .toolbar, .research-pane-navigation, .research-dossier-location, .publication-header, .publication-reader-header");
  var height = 0, rect = target.getBoundingClientRect();
  var container = passageScrollContainers(target)[0];
  bars.forEach(function(bar) {
    if (!bar.getClientRects().length || target.contains(bar) || passageScrollContainers(bar)[0] !== container) return;
    var style = getComputedStyle(bar), bounds = bar.getBoundingClientRect();
    if (style.position === "sticky" && bounds.right > rect.left && bounds.left < rect.right) {
      var topVal = parseFloat(style.top);
      var barTop = Number.isFinite(topVal) ? topVal : Math.max(0, bounds.top);
      height = Math.max(height, barTop + bounds.height, bounds.top <= barTop + 1 ? bounds.bottom : 0);
    }
  });
  target.style.scrollMarginTop = (height + PASSAGE_SCROLL_GAP) + "px";
}

var paragraphContentNode = document.getElementById("paragraph-content");
var paragraphContent = paragraphContentNode ? JSON.parse(paragraphContentNode.textContent) : {};
if (paragraphContentNode) paragraphContentNode.remove();
var paragraphEvidenceRequests = new Map();
async function loadParagraphEvidence(id) {
  var entry = paragraphContent[id], batch = entry?.[4]?.batch, view = document.body.dataset.paragraphEvidenceView;
  if (!view || typeof batch !== "string" || entry[3]) return entry?.[3];
  if (!paragraphEvidenceRequests.has(batch)) {
    var query = new URLSearchParams({view:view, batch:batch});
    var request = LixityComponents.jsonApi(window.LixitySite.endpoint("paragraph-evidence", query))
      .then(function(data) {
        if (!data.ok || data.schema_version !== "lixity-paragraph-evidence-batch/1" ||
            document.body.dataset.paragraphEvidenceView !== view ||
            !data.paragraphs || typeof data.paragraphs !== "object") return;
        Object.entries(data.paragraphs).forEach(function(pair) {
          var target = paragraphContent[pair[0]];
          if (target?.[4]?.batch === batch) target[3] = pair[1];
        });
      }).finally(function() {paragraphEvidenceRequests.delete(batch);});
    paragraphEvidenceRequests.set(batch, request);
  }
  await paragraphEvidenceRequests.get(batch);
  return entry[3];
}
function paragraphEvidenceCount(id, key) {
  var entry = paragraphContent[id];
  if (entry?.[4]) return entry[4].counts[key] || 0;
  var spans = entry?.[3]?.layers?.[key]?.spans;
  return Array.isArray(spans) ? spans.length : 0;
}
document.querySelectorAll("#chapters .ptext > noscript").forEach(function(fallback) {
  fallback.remove();
});
var paragraphChips = Object.create(null);
document.querySelectorAll(".chip[data-target]").forEach(function(chip) {
  paragraphChips[chip.dataset.target] = chip;
});
document.body.classList.add("has-js-paragraphs");

// Search and explicit claim links share one renderer over the original text.
// Interval boundaries are UTF-16 DOM offsets; persisted anchors use codepoints.
// Search/research DOM marks coexist with separate native metric Highlight ranges.
var manuscriptParagraphMarks = Object.create(null);
var manuscriptMotifMarks = Object.create(null);
function renderParagraphText(paragraph, query) {
  var panel = paragraph.closest(".ptext"), content = panel && paragraphContent[panel.id];
  if (!content) return;
  var marks = manuscriptParagraphMarks[panel.id];
  var motifMarks = manuscriptMotifMarks[panel.id];
  if (!query && (!marks || !marks.length) && (!motifMarks || !motifMarks.length)) {
    paragraph.dataset.searchQuery = "";
    if (!paragraph.querySelector("mark") && paragraph.textContent === content[0]) return;
  }
  var selection = window.getSelection(), selected = null;
  if (selection && selection.rangeCount === 1 &&
      (paragraph.contains(selection.anchorNode) || paragraph.contains(selection.focusNode))) {
    function rememberPoint(node, offset) {
      if (!paragraph.contains(node)) return {node: node, offset: offset};
      var prefix = document.createRange();
      prefix.selectNodeContents(paragraph); prefix.setEnd(node, offset);
      return {offset: prefix.toString().length};
    }
    // DOM offsets are UTF-16 positions, including astral characters and text
    // split across search/claim marks. Keep anchor/focus direction as well.
    selected = {anchor: rememberPoint(selection.anchorNode, selection.anchorOffset),
      focus: rememberPoint(selection.focusNode, selection.focusOffset)};
  }
  var text = content[0], spans = [];
  paragraph.dataset.searchQuery = query || "";
  if (query) {
    // Case folding can expand characters such as İ. Match the original text
    // so every interval keeps its DOM offset; the query remains literal data.
    var pattern = window.LixityComponents.literalWhitespaceRegex(query, "gi"), match;
    while (pattern && (match = pattern.exec(text)) !== null) {
      spans.push({start: match.index, end: match.index + match[0].length, search: true});
    }
  }
  (marks || []).forEach(function(mark) { spans.push(mark); });
  (motifMarks || []).forEach(function(mark) { spans.push(mark); });
  var boundaries = Array.from(new Set([0, text.length].concat(spans.flatMap(function(span) {
    return [span.start, span.end];
  })))).sort(function(a, b) { return a - b; });
  var fragment = document.createDocumentFragment();
  for (var i = 0; i < boundaries.length - 1; i++) {
    var start = boundaries[i], end = boundaries[i + 1];
    var active = spans.filter(function(span) { return span.start <= start && span.end >= end; });
    if (!active.length) { fragment.appendChild(document.createTextNode(text.slice(start, end))); continue; }
    var mark = document.createElement("mark");
    var classes = [];
    if (active.some(function(span) {return span.search;})) classes.push("text-hit");
    if (active.some(function(span) {return !span.search && !span.motif;})) classes.push("manuscript-claim-hit");
    if (active.some(function(span) {return span.motif;})) {
      classes.push("motif-hit");
      if (active.some(function(span) {return span.motif && span.current;})) classes.push("motif-hit-current");
    }
    mark.className = classes.join(" ");
    mark.textContent = text.slice(start, end);
    fragment.appendChild(mark);
  }
  paragraph.replaceChildren(fragment);
  if (selected) {
    function restorePoint(point) {
      if (point.node) return point;
      var walker = document.createTreeWalker(paragraph, NodeFilter.SHOW_TEXT), remaining = point.offset;
      while (walker.nextNode()) {
        if (remaining <= walker.currentNode.length) return {node: walker.currentNode, offset: remaining};
        remaining -= walker.currentNode.length;
      }
      return {node: paragraph, offset: paragraph.childNodes.length};
    }
    var anchor = restorePoint(selected.anchor), focus = restorePoint(selected.focus);
    if (selection.setBaseAndExtent) selection.setBaseAndExtent(anchor.node, anchor.offset, focus.node, focus.offset);
    else { selection.collapse(anchor.node, anchor.offset); selection.extend(focus.node, focus.offset); }
  }
}

function renderParagraph(panel, textOnly) {
  var inner = panel.querySelector(".ptext-inner");
  if (inner && inner.querySelector(textOnly ? "p" : ".paragraph-values")) return;
  var content = paragraphContent[panel.id];
  if (!content) return;
  if (!inner) {
    inner = document.createElement("div");
    inner.className = "ptext-inner";
    panel.appendChild(inner);
  }
  if (!inner.querySelector("p")) {
    var text = document.createElement("p");
    text.textContent = content[0];
    text.dataset.searchQuery = "";
    inner.appendChild(text);
    if ((manuscriptParagraphMarks[panel.id] || []).length || (manuscriptMotifMarks[panel.id] || []).length) {
      renderParagraphText(text, "");
    }
  }
  if (textOnly) return;
  var values = document.createElement("details");
  values.className = "paragraph-values";
  var summary = document.createElement("summary");
  summary.textContent = uiLabel("paragraph_values");
  values.appendChild(summary);
  ["anchor", "stats"].forEach(function(name, index) {
    var field = document.createElement("div");
    field.className = name;
    field.textContent = content[index + 1];
    values.appendChild(field);
  });
  inner.appendChild(values);
  if (panel.dataset.markers === "1") {
    var row = document.createElement("div");
    row.className = "row marker-row";
    ["pruefen", "sachcheck", "todo", "achtung"].forEach(function(kind) {
      var button = document.createElement("button");
      button.type = "button";
      button.className = "ctl";
      button.dataset.markerKind = kind;
      button.dataset.line = panel.dataset.start;
      button.textContent = "+ " + uiLabel("marker_" + kind);
      row.appendChild(button);
    });
    var slot = document.createElement("span");
    slot.className = "marker-note-slot";
    slot.dataset.placeholder = uiLabel("marker_note");
    row.appendChild(slot);
    inner.appendChild(row);
  }
  document.dispatchEvent(new CustomEvent("lixity:paragraph-rendered", {detail: panel}));
}

function panelNeedsScroll(panel) {
  var rect = panel.getBoundingClientRect();
  return rect.top >= innerHeight - 24 || rect.bottom <= 0;
}

function toggleParagraph(chip, forceOpen, instant) {
  var panel = document.getElementById(chip.dataset.target);
  if (!panel) return;
  var fromClick = forceOpen === undefined;
  var open = forceOpen === undefined ? !panel.classList.contains("open") : forceOpen;
  if (open) revealChapter(panel);
  // A collapsed panel measures zero height. Scrolling to that stale geometry
  // lands the expanded block past the viewport ("clicks do not get through",
  // imprecise anchors). Expand synchronously whenever a scroll follows.
  var instantExpand = Boolean(open && (instant || (fromClick && panelNeedsScroll(panel))));
  if (instantExpand) panel.classList.add("no-anim");
  panel.classList.toggle("open", open);
  chip.classList.toggle("active", open);
  chip.setAttribute("aria-expanded", open ? "true" : "false");
  if (open) {
    renderParagraph(panel);
    panel.style.borderLeftColor = chip.style.getPropertyValue("--layer-color") || "";
    if (instantExpand) void panel.offsetHeight;
    if (fromClick) {
      scrollAndFlash(panel, {block: "nearest"});
    }
    if (instantExpand) requestAnimationFrame(function () {
      requestAnimationFrame(function () { panel.classList.remove("no-anim"); });
    });
  } else if (!panel.querySelector(".marker-note") && !document.body.classList.contains("manuscript-reading")) {
    var inner = panel.querySelector(".ptext-inner");
    if (inner) inner.remove();
  }
}

function selectLinkedTab(selectedTab) {
  var tablist = selectedTab.closest('[role="tablist"]');
  var tabs = tablist.querySelectorAll('[role="tab"][aria-controls]');
  tabs.forEach(function(tab) {
    var selected = tab === selectedTab;
    tab.setAttribute("aria-selected", String(selected));
    var panel = document.getElementById(tab.getAttribute("aria-controls"));
    if (panel) {
      panel.hidden = !selected;
      panel.setAttribute("role", "tabpanel");
      panel.setAttribute("aria-labelledby", tab.id);
    }
  });
}

function selectStyleTab(tab) {
  selectLinkedTab(tab);
  window.dispatchEvent(new Event("resize"));
}

function availableTabs(tabs) {
  return tabs.filter(function(tab) { return !tab.disabled && !tab.hidden && tab.getAttribute("aria-disabled") !== "true"; });
}

function syncTabStops(container, selector, preferred) {
  var tabs = Array.from(container.querySelectorAll(selector));
  var enabled = availableTabs(tabs);
  var active = enabled.includes(preferred) ? preferred :
    enabled.find(function(tab) { return tab.getAttribute("aria-selected") === "true"; }) || enabled[0];
  tabs.forEach(function(tab) { tab.tabIndex = tab === active ? 0 : -1; });
}

function initKeyboardTabs(container, selector, manual) {
  if (!container || container.dataset.keyboardTabs === "true") return;
  container.dataset.keyboardTabs = "true";
  syncTabStops(container, selector);
  new MutationObserver(function() { syncTabStops(container, selector); }).observe(container,
    {subtree: true, attributes: true, attributeFilter: ["aria-selected", "aria-disabled", "disabled", "hidden"]});
  container.addEventListener("click", function() {
    queueMicrotask(function() { syncTabStops(container, selector); });
  });
  if (manual) container.addEventListener("focusout", function(event) {
    var next = event.relatedTarget;
    if (!(next instanceof Element) || !container.contains(next) || !next.matches(selector)) {
      syncTabStops(container, selector);
    }
  });
  container.addEventListener("keydown", function(event) {
    if (event.defaultPrevented) return;
    var tabs = availableTabs(Array.from(container.querySelectorAll(selector)));
    var index = tabs.indexOf(event.target);
    if (index < 0) return;
    var vertical = container.getAttribute("aria-orientation") === "vertical";
    if (event.key === (vertical ? "ArrowDown" : "ArrowRight")) index = (index + 1) % tabs.length;
    else if (event.key === (vertical ? "ArrowUp" : "ArrowLeft")) index = (index + tabs.length - 1) % tabs.length;
    else if (event.key === "Home") index = 0;
    else if (event.key === "End") index = tabs.length - 1;
    else return;
    event.preventDefault();
    var next = tabs[index];
    if (manual) {
      syncTabStops(container, selector, next);
      next.focus();
      return;
    }
    var focused = document.activeElement;
    next.click();
    // A view may block activation to protect a pending edit or move focus to a newly opened surface.
    if (next.getAttribute("aria-selected") === "true" && document.activeElement === focused) next.focus();
  });
}

function revealStyleTarget(target) {
  if (window.LixityAnalysisScope) window.LixityAnalysisScope.reveal(target);
  var panel = target.closest("#style-panels > .panel");
  var tab = panel && document.getElementById("style-tab-" + panel.id);
  if (tab) selectStyleTab(tab);
}

(function() {
  var list = document.getElementById("style-tabs");
  if (!list) return;
  var firstTab = list.querySelector("[data-style-view]");
  list.hidden = false;
  if (firstTab) selectStyleTab(firstTab);
  list.addEventListener("click", function(event) {
    var tab = event.target.closest("[data-style-view]");
    if (tab) selectStyleTab(tab);
  });
  initKeyboardTabs(list, "[data-style-view]", false);
})();

// --- Universal Accessible Table Sorting -------------------------------
function sortTableByColumn(th) {
  var table = th.closest("table");
  if (!table) return;
  var tbody = table.querySelector("tbody");
  if (!tbody) return;
  var row = th.parentElement;
  if (!row) return;
  var colIndex = Array.prototype.indexOf.call(row.children, th);
  if (colIndex < 0) return;

  var currentSort = th.getAttribute("aria-sort");
  var newDirection = currentSort === "ascending" ? "descending" : "ascending";

  row.querySelectorAll("th").forEach(function(header) {
    if (header === th) header.setAttribute("aria-sort", newDirection);
    else header.removeAttribute("aria-sort");
  });

  var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr"));
  rows.sort(function(a, b) {
    var cellA = a.children[colIndex];
    var cellB = b.children[colIndex];
    var valA = cellA ? (cellA.dataset.sortValue || cellA.textContent).trim() : "";
    var valB = cellB ? (cellB.dataset.sortValue || cellB.textContent).trim() : "";

    var cleanA = valA.replace(/[^0-9.-]+/g, "");
    var cleanB = valB.replace(/[^0-9.-]+/g, "");
    var numA = parseFloat(cleanA);
    var numB = parseFloat(cleanB);
    var isNum = !isNaN(numA) && !isNaN(numB) && valA.match(/[0-9]/) && valB.match(/[0-9]/);

    var cmp = 0;
    if (isNum) {
      cmp = numA - numB;
    } else {
      var lang = document.documentElement.lang || "en";
      cmp = valA.localeCompare(valB, lang, { numeric: true, sensitivity: "base" });
    }
    return newDirection === "ascending" ? cmp : -cmp;
  });

  rows.forEach(function(r) { tbody.appendChild(r); });
  table.dispatchEvent(new CustomEvent("lixity:table-sorted", {
    bubbles: true,
    detail: { column: colIndex, direction: newDirection }
  }));
}

document.addEventListener("click", function(event) {
  var th = event.target.closest("th.sortable, th[data-sort], table[data-sortable] th:not(.no-sort)");
  if (!th) return;
  sortTableByColumn(th);
});

document.addEventListener("keydown", function(event) {
  if (event.key !== "Enter" && event.key !== " ") return;
  var th = event.target.closest("th.sortable, th[data-sort], table[data-sortable] th:not(.no-sort)");
  if (!th || document.activeElement !== th) return;
  event.preventDefault();
  sortTableByColumn(th);
});


// Command palette and workspace-level keyboard commands.
(function () {
  "use strict";

  var paletteDialog = null;
  var searchInput = null;
  var resultsList = null;
  var emptyResults = null;
  var selectedIndex = 0;
  var activeCommands = [];
  var lastFocusedElement = null;
  var paletteShortcuts = "Control+K Meta+K Control+P Meta+P";

  var STANDALONE_DE = {
    cmd_aria_label: "Befehlspalette",
    cmd_empty: "Keine passenden Befehle gefunden.",
    cmd_placeholder: "Befehl eingeben oder suchen...",
    cmd_cat_views: "Ansicht",
    cmd_cat_analysis: "Analyse",
    cmd_cat_research: "Recherche",
    cmd_cat_audio: "Audio & Sprache",
    cmd_cat_export: "Export",
    cmd_layer_dialogue_hint: "Dialoge, Sprecherwechsel & Redeanteile",
    cmd_layer_asl_hint: "Satzlänge & Lesefluss",
    cmd_research_search_title: "Recherche-Suchmaske öffnen",
    cmd_research_new_dossier_title: "Neues Forschungs-Dossier anlegen"
  };

  function cmdText(key, enFallback) {
    if (typeof window.uiLabel === "function") {
      var translated = window.uiLabel(key);
      if (translated && translated !== key) return translated;
    }
    var lang = (document.documentElement.lang || "en").split("-")[0].toLowerCase();
    return (lang === "de" && STANDALONE_DE[key]) || enFallback || key;
  }

  function icon(name) {
    if (window.LixityIcons && typeof window.LixityIcons.create === "function") {
      return window.LixityIcons.create(name, "command-icon");
    }
    return "";
  }

  function activateAnalysisLayer(select, layerValue, workbench) {
    if (typeof switchActiveView === "function") switchActiveView("analysis");
    if (workbench) workbench.dispatch({ type: "surface", value: "document", analysisVisible: true });
    window.LixityComponents.changeSelectOption(select, layerValue);
  }

  function buildAnalysisLayerCommands(workbench, category) {
    var select = document.getElementById("style-layer");
    if (!select || select.disabled || select.options.length < 2) return [];
    var hints = {
      dialogue: cmdText("cmd_layer_dialogue_hint", "Share of words in quotes and marked speech"),
      asl: cmdText("cmd_layer_asl_hint", "Sentence length & rhythm")
    };
    return Array.from(select.options).filter(function(option) {
      return !option.disabled && !option.parentElement.disabled && option.textContent.trim();
    }).map(function(option) {
      var value = option.value;
      var group = option.parentElement.tagName === "OPTGROUP" ? option.parentElement.label.trim() : "";
      var hint = hints[value] || option.dataset.hint;
      return {
        id: value ? "layer-" + value : "layer-off",
        category: group ? category + ": " + group : category,
        title: option.textContent.trim(),
        subtitle: [group, hint].filter(Boolean).join(" · ") || cmdText("cmd_layer_toggle_sub", "Toggle analysis layer in manuscript"),
        icon: value ? "sigma" : "eye",
        action: function () { activateAnalysisLayer(select, value, workbench); }
      };
    });
  }

  function buildChapterCommands(workbench) {
    var chapterSelect = document.getElementById("reader-chapter");
    if (!chapterSelect || !chapterSelect.options) return [];
    var chapterCommands = [];
    Array.prototype.slice.call(chapterSelect.options).forEach(function (opt) {
      var chId = opt.value;
      if (!chId) return;
      var chTitle = (opt.textContent || "").trim() || chId;
      chapterCommands.push({
        id: "chapter-" + chId,
        category: cmdText("cmd_cat_chapters", "Chapters"),
        title: cmdText("cmd_chapter_jump_prefix", "Jump to Chapter:") + " " + chTitle,
        subtitle: cmdText("cmd_chapter_jump_sub", "Open in manuscript reader"),
        icon: "book-open",
        action: function () {
          if (typeof switchActiveView === "function") switchActiveView("analysis");
          if (workbench) workbench.dispatch({ type: "surface", value: "document" });
          var sel = document.getElementById("reader-chapter");
          if (!window.LixityComponents.changeSelectOption(sel, chId)) {
            var target = document.getElementById(chId);
            if (target && typeof scrollAndFlash === "function") scrollAndFlash(target);
          }
        }
      });
    });
    return chapterCommands;
  }

  function getCommands() {
    var workbench = window.LixityWorkbench;
    var state = workbench && typeof workbench.state === "function" ? workbench.state() : {};
    var catViews = cmdText("cmd_cat_views", "Views");
    var catAnalysis = cmdText("cmd_cat_analysis", "Analysis");
    var catResearch = cmdText("cmd_cat_research", "Research");
    var catAudio = cmdText("cmd_cat_audio", "Audio & Speech");
    var catExport = cmdText("cmd_cat_export", "Export");
    var commands = [
      // View switches
      {
        id: "view-analysis",
        category: catViews,
        title: cmdText("cmd_view_analysis_title", "Switch to Manuscript Analysis"),
        subtitle: cmdText("cmd_view_analysis_sub", "Text, metrics and editing"),
        icon: "file-text",
        action: function () {
          if (typeof switchActiveView === "function") {
            switchActiveView("analysis");
          } else {
            if (workbench) workbench.dispatch({ type: "view", value: "analysis" });
            var btn = document.querySelector('[data-view="analysis"], [data-view-pane="analysis"]');
            if (btn) btn.click();
          }
        }
      },
      {
        id: "view-research",
        category: catViews,
        title: cmdText("cmd_view_research_title", "Switch to Research Workspace"),
        subtitle: cmdText("cmd_view_research_sub", "Dossiers, sources, timeline and maps"),
        icon: "archive",
        action: function () {
          if (typeof switchActiveView === "function") {
            switchActiveView("research");
          } else {
            if (workbench) workbench.dispatch({ type: "view", value: "research" });
            var btn = document.querySelector('[data-view="research"], [data-view-pane="research"]');
            if (btn) btn.click();
          }
        }
      },
      {
        id: "view-project",
        category: catViews,
        title: cmdText("cmd_view_project_title", "Switch to Project Settings"),
        subtitle: cmdText("cmd_view_project_sub", "Configuration, targets and registers"),
        icon: "settings",
        action: function () {
          if (typeof switchActiveView === "function") {
            switchActiveView("project");
          } else {
            if (workbench) workbench.dispatch({ type: "view", value: "project" });
            var btn = document.querySelector('[data-view="project"], [data-view-pane="project"]');
            if (btn) btn.click();
          }
        }
      },
      {
        id: "toggle-focus-mode",
        category: catViews,
        title: cmdText("cmd_toggle_focus_title", "Toggle Focus Mode").replace(/\s+\(F\)$/, ""),
        subtitle: cmdText("cmd_toggle_focus_sub", "Distraction-free reading without chrome"),
        shortcut: document.getElementById("reader-focus")?.getClientRects().length ? "F" : "",
        icon: "eye",
        action: function () {
          var focusBtn = document.getElementById("reader-focus");
          if (focusBtn) {
            focusBtn.click();
          } else if (workbench) {
            workbench.dispatch({ type: "focus", value: !state.focus });
          }
        }
      },
      {
        id: "toggle-theme",
        category: catViews,
        title: cmdText("cmd_toggle_theme_title", "Toggle Dark/Light Mode"),
        subtitle: cmdText("cmd_toggle_theme_sub", "Switch workspace color scheme"),
        icon: "lightbulb",
        action: function () {
          window.LixityComponents.toggleTheme();
        }
      }
    ];

    if (window.LixityReader && !document.body.classList.contains("manuscript-writing")) {
      commands.push({
        id: "view-analysis-overview",
        category: catViews,
        title: cmdText("reading_overview", "Analysis overview"),
        subtitle: cmdText("reading_help_overview", "Open measurements, chapter matrix and style comparisons"),
        icon: "layout",
        action: window.LixityReader.showOverview
      });
    }
    if (window.LixityDesktopBridge) {
      commands.push({
        id: "tools-system-status",
        category: catViews,
        title: cmdText("cmd_system_status_title", "System Status & Optional Extensions"),
        subtitle: cmdText("cmd_system_status_sub", "Inspect local PDF/OCR, Zotero, audio and runtime status"),
        icon: "settings",
        action: window.LixityDesktopBridge.openSystemStatus
      });
    }

    if (document.querySelector("#manuscript-write") || document.querySelector("#manuscript-close")) {
      commands.push({
        id: "toggle-manuscript-write",
        category: catViews,
        title: cmdText("cmd_toggle_write_title", "Toggle Write / Read Mode"),
        subtitle: cmdText("cmd_toggle_write_sub", "Switch between manuscript editor and reading view"),
        icon: "edit",
        action: function () {
          if (typeof switchActiveView === "function") switchActiveView("analysis");
          var closeBtn = document.querySelector("#manuscript-close");
          var writeBtn = document.querySelector("#manuscript-write");
          if (closeBtn && !closeBtn.hidden) {
            closeBtn.click();
          } else if (writeBtn) {
            writeBtn.click();
          }
        }
      });
    }

    commands = commands.concat(buildAnalysisLayerCommands(workbench, catAnalysis));
    var analysisSections = [
      {
        id: "metric-pacing",
        category: catAnalysis,
        target: "pacing",
        title: cmdText("cmd_metric_pacing_title", "Show Pacing & Scene Tension"),
        subtitle: cmdText("cmd_metric_pacing_sub", "Scene lengths, staccato and hook cues"),
        icon: "layout"
      },
      {
        id: "metric-style-space",
        category: catAnalysis,
        target: "style",
        title: cmdText("cmd_metric_style_space_title", "Open Style Space Comparison"),
        subtitle: cmdText("cmd_metric_style_space_sub", "Inspect chapter distances in style space"),
        icon: "sliders"
      },
      {
        id: "metric-scenes",
        category: catAnalysis,
        target: "scenes",
        title: cmdText("cmd_metric_scenes_title", "Open Scenes & Registers"),
        subtitle: cmdText("cmd_metric_scenes_sub", "Compare scene registers against project targets"),
        icon: "table"
      }
    ];
    if (document.body && document.body.dataset && document.body.dataset.metricGuide) {
      commands.push({
        id: "open-metric-guide",
        category: catAnalysis,
        title: cmdText("cmd_metric_guide_title", "Measurement & Craft Reference"),
        subtitle: cmdText("cmd_metric_guide_sub", "Open offline definitions, dramaturgical hints and project cutoffs"),
        icon: "help-circle",
        action: function () {
          if (window.LixityDesktopBridge && typeof window.LixityDesktopBridge.openMetricGuide === "function") {
            window.LixityDesktopBridge.openMetricGuide("#scenes");
          } else {
            window.open(document.body.dataset.metricGuide + "#scenes", "_blank", "noopener");
          }
        }
      });
    }
    if (typeof scrollAndFlash === "function") {
      analysisSections.forEach(function(command) {
        var target = document.getElementById(command.target);
        if (!target) return;
        command.action = function () { scrollAndFlash(target); };
        commands.push(command);
      });
    }
    commands = commands.concat([
      // Research
      {
        id: "research-search",
        category: catResearch,
        title: cmdText("cmd_research_search_title", "Open Research Search"),
        subtitle: cmdText("cmd_research_search_sub", "Search sources, citations and dossiers"),
        icon: "search",
        action: function () {
          if (typeof switchActiveView === "function") switchActiveView("research");
          else if (workbench) workbench.dispatch({ type: "view", value: "research" });
          var searchTab = document.querySelector('#research-tab-search, [data-rtab="search"]');
          if (searchTab) searchTab.click();
          var searchField = document.querySelector("#r-search-query, #research-search, .research-search-input, input[name='q']");
          if (searchField) {
            if (typeof scrollAndFlash === "function") scrollAndFlash(searchField, { block: "nearest" });
            searchField.focus({ preventScroll: true });
            searchField.select();
          }
        }
      },
      {
        id: "research-new-dossier",
        category: catResearch,
        title: cmdText("cmd_research_new_dossier_title", "Create New Research Dossier"),
        subtitle: cmdText("cmd_research_new_dossier_sub", "Draft new dossier note with citations"),
        icon: "edit",
        action: function () {
          if (typeof switchActiveView === "function") switchActiveView("research");
          else if (workbench) workbench.dispatch({ type: "view", value: "research" });
          var dosTab = document.querySelector('#research-tab-dossiers, [data-rtab="dossiers"]');
          if (dosTab) dosTab.click();
          openResearchDossierComposer();
        }
      },
      {
        id: "research-timeline",
        category: catResearch,
        title: cmdText("cmd_research_timeline_title", "Open Chronology & Timeline"),
        subtitle: cmdText("cmd_research_timeline_sub", "Inspect claims and events over time"),
        icon: "list-ordered",
        action: function () {
          if (typeof switchActiveView === "function") switchActiveView("research");
          else if (workbench) workbench.dispatch({ type: "view", value: "research" });
          var timelineTab = document.querySelector('#research-tab-timeline, [data-rtab="timeline"]');
          if (timelineTab) timelineTab.click();
          else {
            var claimsTab = document.querySelector('#research-tab-claims, [data-rtab="claims"]');
            if (claimsTab) claimsTab.click();
            var timelineBtn = document.querySelector('#r-open-timeline, [data-claim-view="timeline"], [data-research-tab="timeline"]');
            if (timelineBtn) timelineBtn.click();
          }
        }
      },
      {
        id: "research-canvas",
        category: catResearch,
        title: cmdText("cmd_research_canvas_title", "Visual Relations (JSON Canvas)"),
        subtitle: cmdText("cmd_research_canvas_sub", "Export dossiers and claims as JSON Canvas"),
        icon: "share-2",
        action: function () {
          if (window.LixityResearch && typeof window.LixityResearch.exportCanvas === "function") {
            window.LixityResearch.exportCanvas();
          } else {
            window.location.hash = "#research-canvas";
          }
        }
      },

      // Audio & Speech
      {
        id: "audio-teleprompter",
        category: catAudio,
        title: cmdText("cmd_audio_teleprompter_title", "Open Teleprompter").replace(/\s+\(P\)$/, ""),
        subtitle: cmdText("cmd_audio_teleprompter_sub", "Live pacing with vocal cues and phonetics"),
        shortcut: document.getElementById("reader-teleprompter")?.getClientRects().length ? "P" : "",
        icon: "mic",
        action: function () {
          var pBtn = document.getElementById("reader-teleprompter");
          if (pBtn) {
            pBtn.click();
          } else if (window.LixityTeleprompter && typeof window.LixityTeleprompter.open === "function") {
            window.LixityTeleprompter.open();
          }
        }
      },
      {
        id: "audio-studio",
        category: catAudio,
        title: cmdText("cmd_audio_studio_title", "Open Audio Studio & Recording"),
        subtitle: cmdText("cmd_audio_studio_sub", "Record chapter takes and inspect speech"),
        icon: "play",
        action: function () {
          var studioBtn = document.querySelector("#audio-studio-trigger, [data-action='audio-studio'], #reader-speech");
          if (studioBtn) studioBtn.click();
        }
      },

      // Exports
      {
        id: "export-pdf",
        category: catExport,
        title: cmdText("cmd_export_pdf_title", "Export Manuscript as PDF"),
        subtitle: cmdText("cmd_export_pdf_sub", "Print-ready typeset or editorial report"),
        icon: "download",
        action: function () {
          window.LixityComponents.openManuscriptPdf();
        }
      },
      {
        id: "export-storyboard-canvas",
        category: catExport,
        title: cmdText("cmd_export_storyboard_title", "Export Scenes as JSON Canvas"),
        subtitle: cmdText("cmd_export_storyboard_sub", "Visual storyboard for Obsidian Canvas"),
        icon: "share-2",
        action: function () {
          var apiBase = (document.body && document.body.dataset && document.body.dataset.api) || "/api";
          if (window.lixityDesktop && typeof window.lixityDesktop.saveExport === "function") {
            return window.LixityComponents.saveDownload(() =>
              window.lixityDesktop.saveExport({ path: apiBase + "/canvas", method: "GET" }, "storyboard.canvas")
            );
          }
          var link = document.createElement("a");
          link.href = apiBase + "/canvas";
          link.download = "storyboard.canvas";
          link.click();
        }
      },
      {
        id: "excerpt-paragraph",
        category: catExport,
        title: cmdText("cmd_excerpt_paragraph_title", "Excerpt from Paragraph…"),
        subtitle: cmdText("cmd_excerpt_paragraph_sub", "Exact text with context and marks"),
        icon: "file-text",
        action: function () {
          if (window.LixityExcerpt) window.LixityExcerpt.openParagraph();
        }
      },
      {
        id: "excerpt-chapter",
        category: catExport,
        title: cmdText("cmd_excerpt_chapter_title", "Excerpt from Chapter…"),
        subtitle: cmdText("cmd_excerpt_chapter_sub", "The whole current chapter as an exact excerpt"),
        icon: "book-open",
        action: function () {
          if (window.LixityExcerpt) window.LixityExcerpt.openChapter();
        }
      }
    ]);

    return commands.concat(buildChapterCommands(workbench));
  }

  function createPaletteDOM() {
    var dialog = document.createElement("dialog");
    dialog.id = "command-palette-dialog";
    dialog.className = "command-palette-dialog";
    dialog.setAttribute("aria-label", cmdText("cmd_aria_label", "Command Palette"));

    var wrap = document.createElement("div");
    wrap.className = "command-palette-wrap";

    // Header with search input
    var header = document.createElement("div");
    header.className = "command-palette-header";

    var searchIconWrap = document.createElement("span");
    searchIconWrap.className = "command-palette-search-icon";
    searchIconWrap.append(icon("search"));

    var input = document.createElement("input");
    input.id = "command-palette-search";
    input.className = "command-palette-input";
    input.type = "text";
    input.placeholder = cmdText("cmd_placeholder", "Type a command or search...");
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-label", input.placeholder);
    input.setAttribute("aria-autocomplete", "list");
    input.setAttribute("aria-expanded", "false");
    input.autocomplete = "off";
    input.spellcheck = false;

    var escKbd = document.createElement("kbd");
    escKbd.className = "command-palette-esc-hint";
    escKbd.textContent = "Esc";

    header.appendChild(searchIconWrap);
    header.appendChild(input);
    header.appendChild(escKbd);

    // Results container
    var results = document.createElement("ul");
    results.id = "command-palette-results";
    results.className = "command-palette-results";
    results.setAttribute("role", "listbox");
    results.setAttribute("aria-label", dialog.getAttribute("aria-label"));
    input.setAttribute("aria-controls", results.id);

    var empty = document.createElement("div");
    empty.className = "command-palette-empty";
    empty.setAttribute("role", "status");
    empty.hidden = true;
    empty.textContent = cmdText("cmd_empty", "No matching commands found.");

    // Footer
    var footer = document.createElement("div");
    footer.className = "command-palette-footer";
    var escapeHtml = window.LixityComponents && window.LixityComponents.escapeHtml
      ? window.LixityComponents.escapeHtml
      : function (v) { return String(v); };
    footer.innerHTML =
      '<span class="command-palette-hint"><kbd>↑</kbd><kbd>↓</kbd> ' + escapeHtml(cmdText("cmd_hint_navigate", "Navigate")) + '</span>' +
      '<span class="command-palette-hint"><kbd>↵</kbd> ' + escapeHtml(cmdText("cmd_hint_run", "Run")) + '</span>' +
      '<span class="command-palette-hint"><kbd>Esc</kbd> ' + escapeHtml(cmdText("cmd_hint_close", "Close")) + '</span>';

    wrap.appendChild(header);
    wrap.appendChild(results);
    wrap.appendChild(empty);
    wrap.appendChild(footer);
    dialog.appendChild(wrap);
    document.body.appendChild(dialog);

    // Event listeners
    dialog.addEventListener("click", function (e) {
      if (e.target === dialog) close();
    });

    input.addEventListener("input", function () {
      renderResults(input.value.trim().toLowerCase());
    });

    input.addEventListener("keydown", function (e) {
      if (e.isComposing || e.defaultPrevented) return;
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        if (activeCommands.length) {
          var step = e.key === "ArrowDown" ? 1 : -1;
          setSelectedIndex((selectedIndex + step + activeCommands.length) % activeCommands.length);
        }
      } else if (e.key === "Enter") {
        e.preventDefault();
        executeSelected();
      } else if (e.key === "Escape") {
        e.preventDefault();
        close();
      }
    });

    return { dialog: dialog, input: input, results: results, empty: empty };
  }

  function optionId(command) {
    return "command-palette-option-" + encodeURIComponent(command.id);
  }

  function setSelectedIndex(idx, scroll = true) {
    selectedIndex = idx;
    var items = resultsList.querySelectorAll(".command-palette-item");
    items.forEach(function (item, i) {
      var isSel = i === selectedIndex;
      item.classList.toggle("selected", isSel);
      item.setAttribute("aria-selected", isSel ? "true" : "false");
    });
    var active = items[selectedIndex];
    if (active) {
      searchInput.setAttribute("aria-activedescendant", active.id);
      if (scroll) active.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "instant" });
    } else {
      searchInput.removeAttribute("aria-activedescendant");
    }
  }

  function executeSelected() {
    if (activeCommands.length > 0 && activeCommands[selectedIndex]) {
      var cmd = activeCommands[selectedIndex];
      close();
      try {
        cmd.action();
      } catch (err) {
        console.error("Command palette error executing command:", err);
        if (window.LixityComponents && typeof window.LixityComponents.notify === "function") {
          window.LixityComponents.notify("error", cmdText("cmd_error", "The command could not be completed."));
        } else {
          window.alert(cmdText("cmd_error", "The command could not be completed."));
        }
      }
    }
  }

  function renderResults(query) {
    var commands = getCommands();
    activeCommands = commands.filter(function (cmd) {
      if (!query) return true;
      var text = (cmd.title + " " + cmd.subtitle + " " + cmd.category).toLowerCase();
      return text.indexOf(query) !== -1;
    });

    var hasResults = activeCommands.length > 0;
    resultsList.hidden = !hasResults;
    emptyResults.hidden = hasResults;
    searchInput.setAttribute("aria-expanded", String(hasResults));
    resultsList.replaceChildren();

    var currentCategory = null;
    activeCommands.forEach(function (cmd, idx) {
      if (cmd.category !== currentCategory) {
        currentCategory = cmd.category;
        var catHeader = document.createElement("li");
        catHeader.className = "command-palette-category";
        catHeader.setAttribute("role", "presentation");
        catHeader.textContent = currentCategory;
        resultsList.appendChild(catHeader);
      }

      var li = document.createElement("li");
      li.id = optionId(cmd);
      li.className = "command-palette-item";
      li.setAttribute("role", "option");

      var iconSpan = document.createElement("span");
      iconSpan.className = "command-palette-item-icon";
      iconSpan.append(icon(cmd.icon || "command"));

      var textWrap = document.createElement("div");
      textWrap.className = "command-palette-item-text";

      var titleSpan = document.createElement("span");
      titleSpan.className = "command-palette-item-title";
      titleSpan.textContent = cmd.title;

      var subSpan = document.createElement("span");
      subSpan.className = "command-palette-item-sub";
      subSpan.textContent = cmd.subtitle;

      textWrap.appendChild(titleSpan);
      textWrap.appendChild(subSpan);

      li.appendChild(iconSpan);
      li.appendChild(textWrap);

      if (cmd.shortcut) {
        var kbd = document.createElement("kbd");
        kbd.className = "command-palette-item-shortcut";
        kbd.textContent = cmd.shortcut;
        li.appendChild(kbd);
      }

      li.addEventListener("click", function () {
        selectedIndex = idx;
        executeSelected();
      });

      li.addEventListener("mousemove", function () {
        if (selectedIndex !== idx) {
          setSelectedIndex(idx);
        }
      });

      resultsList.appendChild(li);
    });
    setSelectedIndex(hasResults ? 0 : -1, false);
  }

  function open() {
    if (!paletteDialog) {
      var dom = createPaletteDOM();
      paletteDialog = dom.dialog;
      searchInput = dom.input;
      resultsList = dom.results;
      emptyResults = dom.empty;
    }

    lastFocusedElement = document.activeElement;
    searchInput.value = "";
    renderResults("");

    if (typeof paletteDialog.showModal === "function") {
      paletteDialog.showModal();
    } else {
      paletteDialog.setAttribute("open", "");
    }

    setTimeout(function () {
      searchInput.focus();
    }, 50);
  }

  function close() {
    if (!paletteDialog) return;
    searchInput.setAttribute("aria-expanded", "false");
    setSelectedIndex(-1, false);
    if (typeof paletteDialog.close === "function") {
      paletteDialog.close();
    } else {
      paletteDialog.removeAttribute("open");
    }
    if (lastFocusedElement && typeof lastFocusedElement.focus === "function") {
      lastFocusedElement.focus({ preventScroll: true });
    }
  }

  function isOpen() {
    return paletteDialog && (paletteDialog.open || paletteDialog.hasAttribute("open"));
  }

  function bindLauncher() {
    document.querySelectorAll("[data-open-command-palette]").forEach(function (button) {
      button.setAttribute("aria-keyshortcuts", paletteShortcuts);
      button.hidden = false;
      button.addEventListener("click", open);
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", bindLauncher);
  else bindLauncher();

  window.addEventListener("keydown", function (e) {
    if (e.defaultPrevented || e.isComposing || e.repeat) return;
    if (e.key === "Escape" && isOpen()) {
      e.preventDefault();
      close();
      return;
    }

    var target = e.target instanceof Element ? e.target : document.body;
    if (e.altKey || (!isOpen() && (target.closest('dialog[open], [role="dialog"], [role="menu"]') ||
        document.querySelector("dialog:modal")))) return;

    var isModifier = e.ctrlKey !== e.metaKey;
    var key = e.key ? e.key.toLowerCase() : "";
    if (isModifier && !e.shiftKey && (key === "p" || key === "k")) {
      // The Markdown editor already uses the same chord to insert a link.
      if (key === "k" && target.matches(".markdown-editor-area")) return;
      e.preventDefault();
      if (isOpen()) {
        close();
      } else {
        open();
      }
      return;
    }

    var isInput = target.closest("input, textarea, select, [contenteditable]");
    if (!isInput && !isOpen()) {
      if ((key === "f" && !e.ctrlKey && !e.metaKey && !e.altKey) || (isModifier && e.shiftKey && key === "f")) {
        var focusBtn = document.getElementById("reader-focus");
        if (focusBtn && focusBtn.getClientRects().length) {
          e.preventDefault();
          focusBtn.click();
        }
      }
    }
  }, true);

  window.LixityCommandPalette = {
    open: open,
    close: close,
    isOpen: isOpen,
    getCommands: getCommands
  };
})();

// Presentation for real document links; activation remains with scrollAndFlash.
(function() {
  "use strict";
  var instances = new Set(), listening = false;
  var motion = window.matchMedia("(prefers-reduced-motion: reduce)");
  function refreshAll() { instances.forEach(function(instance) { instance.refresh(); }); }
  function listen() {
    if (listening) return;
    listening = true;
    document.addEventListener("scroll", refreshAll, {capture: true, passive: true});
    window.addEventListener("resize", refreshAll);
    document.addEventListener("toggle", refreshAll, true);
    document.addEventListener("lixity:viewchange", refreshAll);
    motion.addEventListener("change", refreshAll);
  }
  function unlisten() {
    if (instances.size || !listening) return;
    listening = false;
    document.removeEventListener("scroll", refreshAll, true);
    window.removeEventListener("resize", refreshAll);
    document.removeEventListener("toggle", refreshAll, true);
    document.removeEventListener("lixity:viewchange", refreshAll);
    motion.removeEventListener("change", refreshAll);
  }
  function scrollRoot(host) {
    for (var node = host; node && node !== document.body; node = node.parentElement) {
      if (/(auto|scroll)/.test(getComputedStyle(node).overflowY) && node.scrollHeight > node.clientHeight) return node;
    }
    return document.scrollingElement;
  }
  function svgNode(name, attributes) {
    var node = document.createElementNS("http://www.w3.org/2000/svg", name);
    Object.keys(attributes).forEach(function(key) { node.setAttribute(key, attributes[key]); });
    return node;
  }
  function mount(nav, options) {
    if (!nav) return null;
    if (nav._sectionNavigation) { nav._sectionNavigation.refresh(); return nav._sectionNavigation; }
    options = options || {};
    var host = options.host || nav.parentElement, horizontal = Boolean(options.horizontal);
    var entries = Array.from(nav.querySelectorAll("[data-section-link]")).map(function(link) {
      return {link: link, target: document.getElementById(link.dataset.sectionLink)};
    }).filter(function(entry) { return entry.target && host.contains(entry.target); });
    if (!entries.length) return null;
    var svg = null, track, progress, dot;
    if (!horizontal) {
      svg = svgNode("svg", {"aria-hidden": "true", focusable: "false", "data-section-track": ""});
      track = svgNode("path", {"class": "section-track"});
      progress = svgNode("path", {"class": "section-progress", pathLength: "1"});
      dot = svgNode("circle", {r: "3", "data-section-indicator": "", "class": "section-dot"});
      svg.append(track, progress, dot); nav.prepend(svg);
    }
    var frame = 0, disposed = false, current = null, geometry = "", observing = false, observedRoot = null;
    var resize = typeof ResizeObserver === "function" ? new ResizeObserver(schedule) : null;
    function schedule() { if (!disposed && !frame) frame = requestAnimationFrame(update); }
    function visible(node) { return node.isConnected && node.getClientRects().length > 0; }
    function fitOutline(root) {
      var contents = nav.closest("[data-section-contents]");
      if (!contents || getComputedStyle(contents).position !== "sticky") return false;
      var reading = contents.parentElement.getBoundingClientRect();
      var bounds = root === document.scrollingElement ? {top: 0, bottom: innerHeight} : root.getBoundingClientRect();
      var top = Math.max(0, reading.top, bounds.top + (parseFloat(getComputedStyle(contents).top) || 0));
      var height = Math.max(88, Math.floor(Math.min(innerHeight, bounds.bottom, reading.bottom) - top)) + "px";
      if (contents.style.getPropertyValue("--outline-available-height") === height) return false;
      contents.style.setProperty("--outline-available-height", height);
      return true;
    }
    function revealOutlineEntry(entry) {
      var contents = nav.closest("[data-section-contents]");
      if (!entry || !contents || getComputedStyle(contents).position !== "sticky") return;
      var bounds = nav.getBoundingClientRect(), link = entry.link.getBoundingClientRect();
      // Only reveal within the bounded outline. scrollIntoView would also move
      // the reading document and compete with its existing navigation owner.
      if (link.top < bounds.top) nav.scrollTop += Math.floor(link.top - bounds.top);
      else if (link.bottom > bounds.bottom) nav.scrollTop += Math.ceil(link.bottom - bounds.bottom);
    }
    function paint(entry, changedCurrent) {
      // Analysis is a wrapping list of section links, not a progress timeline.
      // Its current link remains owned by the same scroll observation below.
      if (horizontal) return;
      if (!visible(nav)) {
        dot.style.transition = progress.style.transition = "none";
        svg.style.display = "none"; geometry = ""; return;
      }
      svg.style.display = "";
      var box = nav.getBoundingClientRect();
      var points = entries.map(function(item) {
        var rect = item.link.getBoundingClientRect();
        return [rect.left - box.left + nav.scrollLeft - 9, rect.top - box.top + nav.scrollTop + rect.height / 2];
      });
      var path = points.map(function(point, index) { return (index ? "L" : "M") + point.join(","); }).join(" ");
      var changedGeometry = path !== geometry; geometry = path;
      if (changedCurrent || changedGeometry) revealOutlineEntry(entry);
      // Repeated scroll frames must not cancel an in-flight indicator transition.
      var animate = !changedGeometry && !motion.matches;
      dot.style.transition = animate ? "transform 200ms ease-out" : "none";
      progress.style.transition = animate ? "stroke-dasharray 200ms ease-out" : "none";
      if (!changedCurrent && !changedGeometry) return;
      // CSS owns the viewport size; copying scrollWidth here would let the
      // decoration's previous width prevent its parent from shrinking.
      if (changedGeometry) { track.setAttribute("d", path); progress.setAttribute("d", path); }
      var lengths = [0];
      for (var i = 1; i < points.length; i++) lengths.push(lengths[i - 1] + Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]));
      var index = entries.indexOf(entry), point = points[index];
      dot.style.display = progress.style.display = point ? "" : "none";
      if (point) {
        dot.style.transform = "translate(" + point[0] + "px," + point[1] + "px)";
        progress.style.strokeDasharray = (lengths[index] / (lengths[lengths.length - 1] || 1)) + " 1";
      }
    }
    function update() {
      frame = 0;
      if (!nav.isConnected || !host.isConnected) { dispose(); return; }
      var shown = visible(host) && (visible(nav) || options.location && visible(options.location));
      var root = shown ? (horizontal ? document.scrollingElement : scrollRoot(host)) : null;
      var fittedOutline = shown && fitOutline(root);
      if (resize && (shown !== observing || shown && root !== observedRoot)) {
        resize.disconnect(); observing = shown; observedRoot = root;
        if (shown) {
          resize.observe(host); resize.observe(nav);
          if (root !== document.scrollingElement) resize.observe(root);
          entries.forEach(function(entry) { resize.observe(entry.target); });
        }
      }
      var available = shown ? entries.filter(function(entry) { return visible(entry.target); }) : [];
      var selected = null;
      if (available.length) {
        var windowRoot = root === document.scrollingElement;
        var bounds = windowRoot ? {top: 0, bottom: innerHeight, height: innerHeight} : root.getBoundingClientRect();
        var top = Math.max(0, bounds.top), bottom = Math.min(innerHeight, bounds.bottom);
        // A stacked companion can be partly above the viewport. Keep only its
        // compact orientation link inside the visible portion of that scrollport.
        if (options.location) {
          var inset = bounds.top < 0 ? -bounds.top + "px" : "";
          var style = options.location.style;
          if (style.getPropertyValue("--dossier-scrollport-inset") !== inset) {
            style.setProperty("--dossier-scrollport-inset", inset);
          }
        }
        var marker = top + (bottom - top) * .3;
        selected = available[0];
        available.forEach(function(entry) {
          // The shared jump helper clears sticky controls with scroll-margin.
          // On short screens that arrival can be below the usual 30% marker.
          var clearance = parseFloat(getComputedStyle(entry.target).scrollMarginTop) || 0;
          var arrival = Math.min(bottom - 1, Math.max(marker, top + clearance));
          if (entry.target.getBoundingClientRect().top <= arrival + 1) selected = entry;
        });
        var last = available[available.length - 1];
        if (Math.ceil(root.scrollTop + root.clientHeight) >= root.scrollHeight - 1 && last.target.getBoundingClientRect().top < bottom) selected = last;
      }
      var changedCurrent = current !== selected;
      if (changedCurrent) {
        if (current) current.link.removeAttribute("aria-current");
        if (selected) selected.link.setAttribute("aria-current", "true");
        current = selected;
        if (options.onCurrent) options.onCurrent(selected && selected.link);
      }
      paint(selected, changedCurrent || fittedOutline);
    }
    function keyboard(event) {
      if (!horizontal || !["ArrowRight", "ArrowLeft"].includes(event.key)) return;
      var index = entries.findIndex(function(entry) { return entry.link === document.activeElement; });
      var next = index + (event.key === "ArrowRight" ? 1 : -1);
      if (index < 0 || next < 0 || next >= entries.length) return;
      event.preventDefault(); entries[next].link.click(); entries[next].link.focus({preventScroll: true});
      var bounds = nav.getBoundingClientRect(), focused = entries[next].link.getBoundingClientRect();
      if (focused.left < bounds.left) nav.scrollLeft += focused.left - bounds.left;
      else if (focused.right > bounds.right) nav.scrollLeft += focused.right - bounds.right;
    }
    var visibility = new MutationObserver(schedule);
    var watched = new Set();
    entries.map(function(entry) { return entry.target; }).concat(nav).forEach(function(node) {
      for (; node && !watched.has(node); node = node.parentElement) {
        watched.add(node);
        visibility.observe(node, {attributes: true, attributeFilter: ["hidden", "open", "class"]});
      }
    });
    function dispose() {
      if (disposed) return;
      disposed = true; cancelAnimationFrame(frame); visibility.disconnect(); if (resize) resize.disconnect();
      nav.removeEventListener("keydown", keyboard); nav.removeEventListener("click", schedule);
      if (options.onCurrent) options.onCurrent(null);
      var contents = nav.closest("[data-section-contents]");
      if (contents) contents.style.removeProperty("--outline-available-height");
      if (svg) svg.remove();
      delete nav._sectionNavigation; instances.delete(instance); unlisten();
    }
    var instance = {refresh: schedule, dispose: dispose};
    nav._sectionNavigation = instance; nav.addEventListener("keydown", keyboard); nav.addEventListener("click", schedule);
    instances.add(instance); listen(); schedule(); return instance;
  }
  window.LixitySectionNavigation = {mount: mount};
})();

function tenseScopeEnabled() {
  var classes = document.body.classList;
  return classes.contains("only-flags") &&
    (!classes.contains("manuscript-reading") || classes.contains("workbench-analysis"));
}
function tenseScopeActive() {
  return tenseScopeEnabled() && !document.body.classList.contains("text-search-active");
}

// Results and direct drills follow the same visibility rules as the manuscript.
// A folded chapter remains reachable because a drill can expand it.
function passageBlocker(target) {
  if (target.closest(".text-miss")) return "search";
  var chapter = target.closest(".chapter");
  if (chapter && tenseScopeActive() && !chapter.classList.contains("has-flags")) return "tense";
  return null;
}

function setFilter(input, bodyClass, on) {
  if (!input) return;
  input.checked = on;
  document.body.classList.toggle(bodyClass, on);
  if (bodyClass === "only-flags") syncPassageScope();
}

var clearManuscriptSearch, manuscriptSearchHits = null;
function revealPassageScope(target) {
  if (clearManuscriptSearch && passageBlocker(target) === "search") clearManuscriptSearch(false);
  if (passageBlocker(target) === "tense") setFilter(filter, "only-flags", false);
}

function selectAnalysisMetric(key) {
  // Chapter-only measurements intentionally clear a previous paragraph layer.
  window.LixityComponents.changeSelectOption(layer, key || "");
}

function activate(el) {
  if (el.hasAttribute("data-rhythm-min-words") && typeof window.LixityJumpToRhythmGroup === "function") {
    window.LixityJumpToRhythmGroup(el);
    return;
  }
  if (el.hasAttribute("data-metric-feature") && window.LixityMetricContext &&
      window.LixityMetricContext.open(el)) return;
  // drill-down: carry the context filters on the way to the deeper level
  if (el.getAttribute("data-only") && layerOnly) setFilter(layerOnly, "layer-only", true);
  // Opening a cue or its queue must not silently narrow the manuscript to flagged chapters.
  if (el.getAttribute("data-flags") && !el.closest("#flags") && el.dataset.jump !== "#flags") {
    setFilter(document.getElementById("filter-flags"), "only-flags", true);
  }
  if (el.matches("td.z[data-chapter]")) { jumpToChapter(el); return; }
  if (el.hasAttribute("data-line")) { jumpToLine(el); return; }
  var key = el.getAttribute("data-layer");
  if (el.hasAttribute("data-layer")) selectAnalysisMetric(key);
  var jump = el.getAttribute("data-jump");
  var target = jump ? document.querySelector(jump) : null;
  if (target && el.closest("#analysis-measurements")) {
    if (el.dataset.band) {
      target = target.querySelector('[data-feature="' + CSS.escape(el.dataset.band) + '"]') || target;
    }
    if (window.LixityAnalysisNavigation && window.LixityAnalysisNavigation.openMeasurement(el, target)) return;
  }
  var review = el.closest(".character-review, .dialogue-run, .sensory-transition");
  if (target && (key || review) && target.closest("#chapters")) rememberPassageLocation(target);
  if (target) scrollAndFlash(target, {
    analysisVisible: el.hasAttribute("data-layer") ? true : undefined,
    reviewLink: review ? el : null
  });
}

function jumpToLine(row) {
  var line = parseInt(row.getAttribute("data-line"), 10);
  var targetId = row.getAttribute("data-target");
  var panel = targetId ? document.getElementById(targetId) : null;
  if (!panel) {
    var panels = document.querySelectorAll(".ptext[data-start]");
    for (var i = 0; i < panels.length; i++) {
      var start = parseInt(panels[i].getAttribute("data-start"), 10);
      var end = parseInt(panels[i].getAttribute("data-end"), 10);
      if (line >= start && line <= end) { panel = panels[i]; break; }
    }
  }
  var explicitTenseReview = row.hasAttribute("data-review-tense");
  var fromFlag = Boolean(
    explicitTenseReview || row.hasAttribute("data-flags") ||
    row.closest("#flags, [data-flags]")
  );
  var dock = fromFlag && document.getElementById("workspace-context-panel");
  // A requested review opens the explanation even when it is stacked above the text.
  // A table drill in that layout leaves the explanation available at the passage.
  var inspectFlag = fromFlag && (explicitTenseReview || !dock || getComputedStyle(dock).position === "sticky");
  var options = {
    analysisVisible: fromFlag ? true : undefined,
    contextTool: fromFlag ? (inspectFlag && !explicitTenseReview ? "analysis" : "none") : undefined,
    behavior: explicitTenseReview ? "instant" : undefined
  };
  if (panel) {
    // A standalone report restores open blocks when clearing a search.
    // Resolve that scope before opening the requested passage.
    if (!window.LixityReader) revealPassageScope(panel);
    var chip = document.querySelector('.chip[data-target="' + panel.id + '"]');
    if (chip) toggleParagraph(chip, true, true);
    if (row.hasAttribute("data-review-passage")) rememberPassageLocation(panel);
    scrollAndFlash(panel, options);
    if (inspectFlag && window.LixityReader && window.LixityReader.inspectPassage) {
      window.LixityReader.inspectPassage(panel, null, explicitTenseReview ?
        panel.querySelector("[data-reader-flag]") || panel : null);
    }
    if (row.hasAttribute("data-review-passage") && (!explicitTenseReview || !window.LixityReader)) {
      panel.tabIndex = -1;
      panel.focus({preventScroll: true});
    }
    return;
  }
  var chapters = document.querySelectorAll(".chapter[data-start]");
  for (var j = 0; j < chapters.length; j++) {
    var cstart = parseInt(chapters[j].getAttribute("data-start"), 10);
    var cend = parseInt(chapters[j].getAttribute("data-end"), 10);
    if (line >= cstart && line <= cend) {
      scrollAndFlash(chapters[j], options);
      return;
    }
  }
}

// Marker controls (add/resolve/note) live inside jumpable rows; activating
// them must open the note field only – never also scroll the page.
function isMarkerControl(el) {
  return !!el.closest("[data-marker-kind], [data-marker-resolve], [data-marker-reopen], [data-marker-remove], [data-marker-remove-done], [data-marker-filter], .marker-note, .marker-note-slot");
}

// Unified interaction contract: every content drill-down is a [role="button"]
// (KPI tile, band row, loading bar, table row, heatmap cell) or carries
// data-jump / data-line. Native controls use <button>/<select>.
var INTERACTIVE = "[data-jump], [data-line], [role='button'], td.z[data-chapter]";

document.addEventListener("click", function (event) {
  var fold = event.target.closest("[data-chapter-toggle]");
  if (fold) { toggleChapter(fold); return; }
  var chip = event.target.closest(".chip");
  if (chip) { toggleParagraph(chip); return; }
  var target = event.target.closest(INTERACTIVE);
  if (target && !target.closest(".controls") && !isMarkerControl(event.target)) {
    if (target.matches("a") && (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0)) return;
    // The scripted drill owns scrolling. A second native fragment navigation
    // also fires hashchange and can discard keyboard focus in Firefox.
    if (target.matches('a[href^="#"]')) {
      event.preventDefault();
      if (location.hash !== target.getAttribute("href")) history.pushState(null, "", target.getAttribute("href"));
    }
    activate(target);
  }
});
document.addEventListener("keydown", function (event) {
  if (event.defaultPrevented) return;
  if (event.key === "Escape") {
    // Dialogs and other workspace views own Escape while analysis is hidden.
    if (document.querySelector("dialog[open]")) return;
    var analysisPane = document.getElementById("view-pane-analysis");
    if (analysisPane && !analysisPane.classList.contains("active")) return;
    closeNoteField();
    document.querySelectorAll(".ptext.open").forEach(function (panel) {
      var chip = document.querySelector('.chip[data-target="' + panel.id + '"]');
      if (chip) toggleParagraph(chip, false);
      else panel.classList.remove("open");
    });
    return;
  }
  if (event.key !== "Enter" && event.key !== " ") return;
  var el = event.target.closest ? event.target.closest(INTERACTIVE) : null;
  if (el && el.tagName !== "BUTTON" && !el.closest(".controls") && !isMarkerControl(event.target)) {
    event.preventDefault();
    activate(el);
  }
});
var filter = document.getElementById("filter-flags");
if (filter) {
  filter.addEventListener("change", function() {
    var update = function() { setFilter(filter, "only-flags", filter.checked); };
    if (window.LixityReader) window.LixityReader.retain(update);
    else update();
  });
}
// --- Manuscript search -------------------------------------------------
// The author could not search the manuscript itself, only the research
// archive. This filters the paragraph blocks in place: chapters without a
// match collapse away, matches are marked, and the arrows step through them.
(function () {
  var input = document.getElementById("text-search");
  if (!input) return;
  var status = document.getElementById("text-search-status");
  var prev = document.getElementById("text-search-prev");
  var next = document.getElementById("text-search-next");
  var clear = document.getElementById("text-search-clear");
  var group = input.closest(".text-search-group");
  var cursor = -1;
  var restored = null;
  var query = "";

  var structuralSearch = new WeakMap();
  function literalPattern(text) {
    return window.LixityComponents.literalWhitespaceRegex(text, "i");
  }
  function paintMatch(paragraph, query, structural, pattern) {
    if (!structural) {
      if ((paragraph.dataset.searchQuery || "") !== query) renderParagraphText(paragraph, query);
      return;
    }
    if (structural.query === query) return;
    structural.query = query;
    var text = structural.text;
    var regex = query && (pattern || literalPattern(query)), match = regex ? regex.exec(text) : null;
    if (!match) { paragraph.textContent = text; return; }
    var index = match.index;
    var hit = document.createElement("mark"); hit.className = "text-hit"; hit.textContent = match[0];
    paragraph.replaceChildren(document.createTextNode(text.slice(0, index)), hit, document.createTextNode(text.slice(index + match[0].length)));
  }

  function apply(direction) {
    var t0 = (window.performance && performance.now) ? performance.now() : Date.now();
    query = input.value.trim();
    var hits = [];
    cursor = -1;
    var pattern = literalPattern(query);
    var blocks = Array.prototype.slice.call(
      document.querySelectorAll("#chapters .ptext, #chapters .reader-structural")
    );
    if (query && restored === null) {
      restored = new Set(blocks.filter(function(block) { return block.classList.contains("open"); }));
    }
    blocks.forEach(function (block) {
      var structural = structuralSearch.get(block);
      if (!structural && block.matches(".reader-structural")) {
        structural = {text: block.textContent, query: ""};
        structuralSearch.set(block, structural);
      }
      var text = structural ? structural.text : paragraphContent[block.id]?.[0];
      var match = Boolean(pattern) && text !== undefined && pattern.test(text);
      block.classList.toggle("text-miss", Boolean(query) && !match);
      var chip = paragraphChips[block.id];
      if (restored !== null && chip) {
        var open = !query && restored.has(block);
        if (block.classList.contains("open") !== open) toggleParagraph(chip, open);
      }
      var paragraph = structural ? block : block.querySelector("p");
      if (paragraph) paintMatch(paragraph, match ? query : "", structural, pattern);
      if (match) hits.push(block);
    });
    if (!query) restored = null;
    document.querySelectorAll("#chapters .chapter").forEach(function (chapter) {
      var miss = Boolean(query) && !chapter.querySelector(".ptext:not(.text-miss), .reader-structural:not(.text-miss)");
      chapter.classList.toggle("text-miss", miss);
    });
    // Keep an empty result distinct from an inactive search for reader navigation.
    manuscriptSearchHits = query ? hits : null;
    document.body.classList.toggle("text-search-active", Boolean(query));
    syncPassageScope();
    [prev, next].forEach(function(button) {
      if (!button) return;
      button.hidden = !hits.length;
      button.disabled = !hits.length;
    });
    if (clear) clear.hidden = !query;
    if (status) {
      if (!query) status.textContent = "";
      else if (!hits.length) status.textContent = uiLabel("text_search_none");
      else status.textContent = uiFormat("text_search_count", {
        matches: hits.length,
        paragraphs: blocks.length
      });
    }
    if (query && !hits.length && group && group.contains(document.activeElement)) {
      // Removing all chapter results can move the search feedback behind the
      // sticky reader. Keep the active field, its status and Clear available.
      var bounds = group.getBoundingClientRect(), toolbar = group.closest(".toolbar");
      var boundary = toolbar && getComputedStyle(toolbar).position === "sticky" ? 0 : readingViewportTop();
      if (bounds.top < boundary || bounds.bottom > innerHeight) {
        setPassageScrollMargin(group);
        window.LixityComponents.scrollIntoViewSafe(group, {block: "nearest", behavior: "instant"});
      }
    }
    var dur = ((window.performance && performance.now) ? performance.now() : Date.now()) - t0;
    if (window.LixityLog && query) {
      window.LixityLog.perf("search", dur, {queryLength: query.length, matches: hits.length, total: blocks.length});
    }
    if (hits.length && direction) {
      if (direction === -1) cursor = 0;
      step(direction === -1 ? -1 : 1);
    }
  }

  function step(direction) {
    var hits = manuscriptSearchHits;
    if (!hits || !hits.length) return;
    if (window.LixityWorkbench && window.LixityWorkbench.state().surface === "overview") {
      window.LixityWorkbench.dispatch({type: "surface", value: "document"});
    }
    if (cursor < 0 && direction < 0) cursor = 0;
    cursor = (cursor + direction + hits.length) % hits.length;
    var block = hits[cursor];
    rememberPassageLocation(block);
    var chip = paragraphChips[block.id];
    if (chip) {
      if (block.classList.contains("open")) revealChapter(block);
      else toggleParagraph(chip, true, true);
    }
    var structural = structuralSearch.get(block);
    var paragraph = structural ? block : block.querySelector("p");
    if (paragraph) paintMatch(paragraph, query, structural);
    scrollAndFlash(paragraph && paragraph.querySelector("mark.text-hit") || block, {block: "center", behavior: "instant"});
  }

  var pending = null;
  input.addEventListener("input", function () {
    if (pending) clearTimeout(pending);
    pending = setTimeout(function() { pending = null; apply(); }, 120);
  });
  input.addEventListener("keydown", function (event) {
    if (event.defaultPrevented || event.isComposing) return;
    if (event.key === "Enter") {
      event.preventDefault();
      if (pending) { clearTimeout(pending); pending = null; apply(event.shiftKey ? -1 : 1); }
      else step(event.shiftKey ? -1 : 1);
    }
    if (event.key === "Escape") { event.preventDefault(); clearTimeout(pending); pending = null; input.value = ""; apply(); }
  });
  function navigate(direction) {
    if (pending) { clearTimeout(pending); pending = null; apply(direction); }
    else step(direction);
  }
  if (next) next.addEventListener("click", function () { navigate(1); });
  if (prev) prev.addEventListener("click", function () { navigate(-1); });
  clearManuscriptSearch = function(focus) {
    clearTimeout(pending); pending = null; input.value = ""; apply();
    if (focus) input.focus();
  };
  if (clear) clear.addEventListener("click", function() { clearManuscriptSearch(true); });
  var searchBadge = input.parentElement.querySelector(".search-kbd-badge");
  if (searchBadge && /Mac/.test(navigator.platform)) searchBadge.textContent = "⌘F";
  window.addEventListener("keydown", function (e) {
    if (e.defaultPrevented || e.isComposing || e.repeat || e.altKey) return;
    var find = e.ctrlKey !== e.metaKey && !e.shiftKey && (e.key === "f" || e.key === "F");
    var quickFind = e.key === "/" && !e.ctrlKey && !e.metaKey;
    if (!find && !quickFind) return;
    var target = e.target instanceof Element ? e.target : document.body;
    if (target.closest('dialog[open], [role="dialog"], [role="menu"]') || document.querySelector("dialog:modal")) return;
    if (quickFind && target.closest("input, textarea, select, [contenteditable]")) return;
    if (!input.getClientRects().length) return;
    e.preventDefault();
    input.focus();
    input.select();
  });
})();

var paragraphReset = document.getElementById("paragraph-filter-reset");
var paragraphFilterEmpty = document.getElementById("paragraph-filter-empty");
var paragraphFilterSuspended = document.getElementById("paragraph-filter-suspended");
var currentPassageControl = document.getElementById("reader-inspect-current");
if (paragraphReset) paragraphReset.addEventListener("click", function() {
  var clear = function() {
    setFilter(filter, "only-flags", false);
    var options = filter && filter.closest("details");
    var trigger = options && !options.open ? options.querySelector("summary") : filter;
    if (trigger) trigger.focus({preventScroll: true});
  };
  if (window.LixityReader) window.LixityReader.retain(clear);
  else clear();
});
// Do not advertise filters or chapter toggles in a static, uninitialized report.
document.body.classList.add("has-js-dashboard-controls");
var microhint = document.getElementById("microhint");
if (microhint) {
  var dismissHint = function () {
    microhint.classList.add("gone");
    document.removeEventListener("click", dismissHint);
    window.clearTimeout(hintTimer);
  };
  var hintTimer = window.setTimeout(dismissHint, 9000);
  document.addEventListener("click", dismissHint);
}

var layer = document.getElementById("style-layer");
var layerLegend = document.getElementById("layer-legend");
var layerReference = document.getElementById("layer-metric-reference");

function selectedLayerOption() {
  return layer && layer.selectedIndex >= 0 ? layer.options[layer.selectedIndex] : null;
}

function chipLayers(chip) {
  if (!chip._layers) {
    var raw = chip.getAttribute("data-layers");
    try { chip._layers = raw ? JSON.parse(raw) : {}; } catch (err) { chip._layers = {}; }
    Object.entries(chip._layers).forEach(function(entry) {
      var row = entry[1];
      if (row.length === 3) chip._layers[entry[0]] = [null, row[1], null, row[0], false, null, row[2]];
    });
  }
  return chip._layers;
}

function layerValueText(info, option) {
  return option.textContent + ": " + info[3] + " " + option.dataset.unit;
}

function layerDirection(score) {
  return uiLabel(score < 0 ? "layer_below" : score > 0 ? "layer_above" : "layer_at");
}

function layerChipDescription(panel, info, option) {
  var lines = panel && panel.dataset.start;
  if (lines && panel.dataset.end !== lines) lines += "–" + panel.dataset.end;
  var text = info ? layerValueText(info, option) : uiLabel("comparison_missing_mark");
  if (Number.isFinite(info?.[2])) text += " · " + layerDirection(info[2]);
  return lines ? uiLabel("line") + " " + lines + " · " + text : text;
}

var layerOnly = document.getElementById("layer-only");
var layerPrevious = document.getElementById("layer-prev");
var layerNext = document.getElementById("layer-next");
var layerPosition = document.getElementById("layer-position");
var layerPositionText = layerPosition && layerPosition.appendChild(document.createElement("span"));
var layerCount = document.getElementById("layer-legend-count");
var comparisonToggle = document.getElementById("analysis-comparison-enabled");
var comparisonCandidates = [], reachableOutliers = [];

function syncPassageScope() {
  reachableOutliers = comparisonCandidates.filter(function(chip) {
    return chip._panel && !passageBlocker(chip._panel);
  });
  var tenseEnabled = tenseScopeEnabled();
  var searching = document.body.classList.contains("text-search-active");
  if (paragraphReset) paragraphReset.hidden = !tenseEnabled;
  if (paragraphFilterEmpty) paragraphFilterEmpty.hidden = !tenseScopeActive() ||
    Boolean(document.querySelector("#chapters .chapter.has-flags"));
  if (paragraphFilterSuspended) paragraphFilterSuspended.hidden = !tenseEnabled || !searching;
  if (currentPassageControl) {
    var passage = searching ? "#chapters .ptext:not(.text-miss)" :
      tenseEnabled ? "#chapters .chapter.has-flags .ptext" : "#chapters .ptext";
    currentPassageControl.disabled = !document.querySelector(passage);
  }
  var option = selectedLayerOption();
  if (layerCount) {
    var comparable = Number(option?.dataset.comparable);
    var label = !layer?.value || option?.dataset.inlineEvidence === "1" ? "" :
      comparable ? uiFormat("layer_coverage", {
        notable: reachableOutliers.length, comparable: comparable, total: layerLegend.dataset.profiled
      }) : uiLabel("layer_unavailable");
    if (layerCount.textContent !== label) layerCount.textContent = label;
  }
  syncOutlierNavigation();
  document.dispatchEvent(new CustomEvent("lixity:passage-scope-change"));
}

function currentOutlierPassage() {
  var selection = window.getSelection();
  var node = selection && !selection.isCollapsed && selection.focusNode;
  var element = node && (node.nodeType === 1 ? node : node.parentElement);
  var selected = element && element.closest("#chapters .ptext");
  if (selected && !passageBlocker(selected)) return selected;
  var focused = document.activeElement && document.activeElement.closest("#chapters .ptext");
  if (focused) {
    var bounds = focused.getBoundingClientRect();
    var boundary = readingViewportTop();
    if (bounds.height > 0 && bounds.bottom > boundary && bounds.top < innerHeight) return focused;
  }
  var pending = window.LixityReader && window.LixityReader.pendingComparisonPassage();
  if (pending) return pending;
  var anchor = window.LixityReader && window.LixityReader.capture();
  if (anchor) return anchor.panel;
  // Standalone reports use the same navigation without the continuous reader.
  return Array.prototype.find.call(document.querySelectorAll("#chapters .ptext.open"), function(panel) {
    var bounds = panel.getBoundingClientRect();
    return bounds.height > 0 && bounds.bottom > 0 && bounds.top < innerHeight;
  }) || null;
}

function syncOutlierNavigation() {
  var option = selectedLayerOption();
  var comparing = Boolean(layer?.value) && option?.dataset.inlineEvidence !== "1" &&
    Number(option?.dataset.comparable) > 0 && (!comparisonToggle || comparisonToggle.checked) &&
    (!document.body.classList.contains("manuscript-reading") ||
      (document.body.classList.contains("workbench-analysis") && !document.body.classList.contains("reader-focus") &&
        !document.body.classList.contains("workbench-overview")));
  var chips = reachableOutliers, panel = comparing && chips.length && layerPosition ? currentOutlierPassage() : null;
  var position = panel ? chips.findIndex(function(chip) { return chip.dataset.target === panel.id; }) + 1 : 0;
  if (layerPosition) {
    // Both labels must occupy the same space. Wrapping the toolbar changes
    // the first visible passage, which would otherwise change this label again.
    if (layerPosition.dataset.total !== String(chips.length)) {
      layerPosition.dataset.total = chips.length;
      layerPosition.dataset.pending = uiFormat("layer_position_pending", {total: chips.length});
      layerPosition.dataset.numbered = uiFormat("layer_position", {current: chips.length, total: chips.length});
    }
    var text = position ? uiFormat("layer_position", {current: position, total: chips.length}) : layerPosition.dataset.pending;
    if (layerPositionText.textContent !== text) layerPositionText.textContent = text;
    if (layerPosition.getAttribute("aria-label") !== text) layerPosition.setAttribute("aria-label", text);
  }
  var layerNav = layerPosition && layerPosition.closest(".layer-nav, .reader-outlier-navigation");
  if (layerNav) layerNav.hidden = !comparing;
  var disabled = !chips.length || !comparing;
  if (layerPrevious) layerPrevious.disabled = disabled;
  if (layerNext) layerNext.disabled = disabled;
}

function stepOutlier(direction) {
  var chips = reachableOutliers;
  if (!chips.length) return;
  var panel = currentOutlierPassage();
  var candidates = direction < 0 ? chips.slice().reverse() : chips;
  var chip = panel && candidates.find(function(candidate) {
    return Boolean(panel.compareDocumentPosition(candidate._panel) & (direction < 0 ? 2 : 4));
  });
  chip = chip || candidates[0];
  var target = chip._panel;
  // A selection supplies the first origin, then the new passage owns later steps.
  var selection = window.getSelection();
  if (selection && !selection.isCollapsed) selection.removeAllRanges();
  toggleParagraph(chip, true, true);
  rememberPassageLocation(target);
  scrollAndFlash(target, {analysisVisible: true});
  syncOutlierNavigation();
}

function paintLayerAction(panel, info) {
  var actions = panel._paragraphActions || (panel._paragraphActions = panel.querySelector(".reader-paragraph-actions"));
  if (!actions) return;
  var shown = document.body.classList.contains("workbench-analysis") && !document.body.classList.contains("workbench-overview") &&
    !document.body.classList.contains("reader-focus") && (!comparisonToggle || comparisonToggle.checked);
  var notable = Boolean(shown && info && info[4] === true);
  var option = selectedLayerOption();
  var description = notable ? layerChipDescription(panel, info, option) : "";
  if (!actions._metricBase) actions._metricBase = {label: actions.getAttribute("aria-label"), help: actions.dataset.help};
  if (notable) {
    var fullLabel = description + " · " + actions._metricBase.label;
    if (actions.getAttribute("aria-label") !== fullLabel) actions.setAttribute("aria-label", fullLabel);
    actions.dataset.help = description + " · " + actions._metricBase.help;
    actions.dataset.layerSymbol = info[2] < 0 ? "↓" : "↑";
  } else if (actions.dataset.layerSymbol) {
    actions.setAttribute("aria-label", actions._metricBase.label);
    actions.dataset.help = actions._metricBase.help;
    delete actions.dataset.layerSymbol;
  }
  var marker = panel._comparisonMarker;
  if (!marker && (notable || panel.querySelector(":scope > .reader-comparison-value"))) {
    marker = panel._comparisonMarker = panel.querySelector(":scope > .reader-comparison-value");
  }
  if (!marker && notable && info[3] !== undefined) {
    marker = document.createElement("button"); marker.type = "button";
    marker.className = "reader-comparison-value";
    marker.addEventListener("click", function() {
      if (window.LixityAnalysisEvidence && LixityAnalysisEvidence.available()) LixityAnalysisEvidence.inspect(panel, marker);
      else actions.click();
    });
    panel.prepend(marker);
    panel._comparisonMarker = marker;
  }
  if (marker) {
    marker.hidden = !notable;
    if (notable) {
      var unit = option?.dataset.unit;
      var text = actions.dataset.layerSymbol + " " + info[3] + (unit ? " " + unit : "");
      if (marker.textContent !== text) marker.textContent = text;
      var aria = description + ". " + uiLabel("evidence_inspect");
      if (marker.getAttribute("aria-label") !== aria) marker.setAttribute("aria-label", aria);
      if (marker.title !== description) marker.title = description;
    }
  }
}

function syncEvidenceLegend() {
  var legend = document.getElementById("layer-evidence-legend");
  var toggle = document.getElementById("analysis-evidence-enabled");
  var selectedOption = selectedLayerOption();
  var selected = Boolean(layer?.value);
  var unavailable = Boolean(selectedOption && selectedOption.dataset.available === "0");
  var note = document.getElementById("layer-language-unavailable");
  if (note) note.hidden = !unavailable;
  if (toggle) toggle.disabled = !selected || unavailable;
  if (legend) legend.hidden = unavailable || !toggle || !toggle.checked;
  var inlineOnly = Boolean(selectedOption && selectedOption.dataset.inlineEvidence === "1");
  var comparisonUnavailable = document.getElementById("layer-comparison-unavailable");
  if (comparisonUnavailable) comparisonUnavailable.hidden = !inlineOnly || unavailable;
  var comparison = document.getElementById("layer-comparison-legend");
  if (comparison) comparison.hidden = unavailable || inlineOnly || Boolean(comparisonToggle && !comparisonToggle.checked);
  var comparisonControls = comparisonToggle && comparisonToggle.closest(".reader-comparison-controls");
  if (comparisonControls) comparisonControls.hidden = !selected || unavailable || inlineOnly;
  var question = document.getElementById("reader-analysis-question");
  if (question) {
    var prompt = selected && !unavailable ? uiLabel("evidence_review_" + layer.value) : "";
    question.textContent = prompt;
    question.hidden = !prompt;
  }
  var instruction = document.getElementById("analysis-evidence-instruction");
  if (instruction && layer) instruction.textContent = uiLabel(
    layer.value === "sticky" ? "evidence_sticky_instruction" : "evidence_open_instruction"
  );
  if (layerLegend) layerLegend.hidden = !selected ||
    (!unavailable && !inlineOnly && Boolean(legend && legend.hidden && comparison && comparison.hidden));
}

var allChips = null, comparisonStrips = null;
function applyLayer() {
  var key = layer ? layer.value : "";
  var option = selectedLayerOption();
  var comparing = !!key && option?.dataset.available !== "0" && option?.dataset.inlineEvidence !== "1" &&
    (!comparisonToggle || comparisonToggle.checked);
  document.body.classList.toggle("layer-on", !!key);
  document.body.classList.toggle("comparison-on", comparing);
  if (!allChips) {
    allChips = Array.from(document.querySelectorAll("#chapters .chip"), function(chip) {
      chip._baseDescription = chip.getAttribute("aria-label");
      return chip;
    });
    comparisonStrips = Array.from(document.querySelectorAll("#chapters [data-comparison-gaps]"), function(strip) {
      var status = strip.previousElementSibling;
      return {strip: strip, status: status, note: status.querySelector("p"), gaps: JSON.parse(strip.dataset.comparisonGaps)};
    });
  }
  comparisonStrips.forEach(function(chapter) {
    var gap = comparing && chapter.gaps[key];
    var caution = comparing && chapter.strip.dataset.nearZeroMajority === key;
    chapter.strip.classList.toggle("comparison-gap", Boolean(gap));
    chapter.status.hidden = !gap && !caution;
    if (gap) chapter.note.textContent = uiLabel("paragraph_comparison_chapter_unavailable") + " " +
      uiLabel("paragraph_comparison_" + gap);
    else if (caution) chapter.note.textContent = uiLabel("paragraph_comparison_near_zero_majority");
  });
  var nextOutliers = [];
  allChips.forEach(function (chip) {
    var info = key ? chipLayers(chip)[key] : null;
    var panel = chip._panel || (chip._panel = document.getElementById(chip.dataset.target));
    var notable = Boolean(info && info[4] === true);
    var scored = comparing && Number.isFinite(info?.[2]);
    chip.classList.toggle("layer-unavailable", comparing && !scored);
    if (scored) {
      chip.style.setProperty("--layer-color", info[0]);
      chip.classList.add("has-layer");
      chip.classList.toggle("outlier", notable);
      if (notable) nextOutliers.push(chip);
    } else if (chip.classList.contains("has-layer")) {
      chip.style.removeProperty("--layer-color");
      chip.classList.remove("has-layer", "outlier");
    }
    if (comparing) {
      var description = layerChipDescription(panel, info, option);
      chip.setAttribute("data-tip", description);
      chip.removeAttribute("title");
      chip.setAttribute("aria-label", description);
    } else if (chip.hasAttribute("data-tip") || !chip.hasAttribute("title")) {
      chip.removeAttribute("data-tip");
      var base = chip._baseDescription;
      if (base) { chip.setAttribute("title", base); chip.setAttribute("aria-label", base); }
    }
    if (panel) {
      if (notable) {
        panel.classList.add("metric-notable");
        panel.style.setProperty("--paragraph-layer-color", info[0]);
      } else if (panel.classList.contains("metric-notable")) {
        panel.classList.remove("metric-notable");
        panel.style.removeProperty("--paragraph-layer-color");
      }
      if (info || panel._comparisonMarker || panel.querySelector(":scope > .reader-comparison-value")) {
        paintLayerAction(panel, info);
      }
    }
  });
  comparisonCandidates = nextOutliers;
  if (layerLegend) {
    layerLegend.hidden = !key;
    if (key && layer) {
      if (option) {
        var title = document.getElementById("layer-legend-title");
        var hint = option.getAttribute("data-hint") || "";
        if (title) {
          title.textContent = option.dataset.unit ? option.textContent + " · " + option.dataset.unit : option.textContent;
          if (hint) title.setAttribute("data-tip", hint);
          else title.removeAttribute("data-tip");
        }
        var comparisonHint = document.getElementById("layer-comparison-hint");
        if (comparisonHint) comparisonHint.textContent = hint;
        if (layerReference) layerReference.hash = option.dataset.reference;
        var evidenceHint = document.getElementById("layer-evidence-hint");
        if (evidenceHint) evidenceHint.textContent = uiFormat(key === "asl" ? "legend_counted_sentences_hint" : "legend_counted_text_hint", {metric: option.textContent});
        var comparable = Number(option.dataset.comparable);
        if (layerOnly) layerOnly.disabled = comparable === 0 || !comparing;
        if (comparable === 0 || !comparing) setFilter(layerOnly, "layer-only", false);
      }
    }
  }
  syncPassageScope();
  syncEvidenceLegend();
  document.dispatchEvent(new CustomEvent("lixity:analysis-layer-change"));
}

var evidenceLegendToggle = document.getElementById("analysis-evidence-enabled");
if (evidenceLegendToggle) evidenceLegendToggle.addEventListener("change", syncEvidenceLegend);
if (comparisonToggle) comparisonToggle.addEventListener("change", applyLayer);

if (layerOnly) {
  layerOnly.addEventListener("change", function () {
    document.body.classList.toggle("layer-only", layerOnly.checked);
  });
}
if (layerPrevious) layerPrevious.addEventListener("click", function() { stepOutlier(-1); });
if (layerNext) layerNext.addEventListener("click", function() { stepOutlier(1); });
var outlierFrame = null;
function scheduleOutlierNavigation() {
  if (outlierFrame !== null) return;
  outlierFrame = requestAnimationFrame(function() { outlierFrame = null; syncOutlierNavigation(); });
}
var outlierScrollTimer = null;
document.addEventListener("scroll", function() {
  clearTimeout(outlierScrollTimer);
  outlierScrollTimer = setTimeout(scheduleOutlierNavigation, 120);
}, {capture: true, passive: true});
document.addEventListener("scrollend", function() {
  clearTimeout(outlierScrollTimer); scheduleOutlierNavigation();
}, {capture: true, passive: true});
document.addEventListener("selectionchange", scheduleOutlierNavigation);
document.addEventListener("focusin", scheduleOutlierNavigation);

function jumpToChapter(cell) {
  var key = cell.getAttribute("data-layer");
  if (cell.hasAttribute("data-layer")) selectAnalysisMetric(key);
  var section = document.getElementById("ch-" + cell.getAttribute("data-chapter"));
  if (!section) return;
  rememberPassageLocation(section);
  scrollAndFlash(section, {analysisVisible: cell.hasAttribute("data-layer") ? true : undefined});
}

if (layer) {
  layer.addEventListener("change", applyLayer);
  applyLayer();
}

document.addEventListener("lixity:reader-ready", applyLayer);
document.addEventListener("lixity:workbench-change", function() {
  document.querySelectorAll("#chapters .ptext.metric-notable").forEach(function(panel) {
    var chip = paragraphChips[panel.id];
    paintLayerAction(panel, chip && layer ? chipLayers(chip)[layer.value] : null);
  });
  syncPassageScope();
});
function jsonApi(url, options, responseType) {
  return window.LixityComponents.jsonApi(url, options, responseType);
}

function markerApi(payload) {
  return window.LixityComponents.postJson(window.LixitySite.endpoint("marker-" + payload._action), payload);
}
function closeNoteField() {
  var editor = document.querySelector("[data-marker-editor]");
  if (!editor || editor.dataset.pending === "1") return;
  var trigger = editor._markerTrigger;
  editor.remove();
  if (trigger && trigger.isConnected) trigger.focus();
}

function openNoteField(button) {
  var previous = document.querySelector("[data-marker-editor]");
  if (previous) {
    var draft = previous.querySelector(".marker-note");
    if (previous.dataset.pending === "1" || draft.value || previous._markerTrigger === button) {
      if (!draft.disabled) draft.focus();
      return;
    }
    closeNoteField();
  }
  var row = button.closest(".marker-row");
  var slot = row && row.querySelector(".marker-note-slot");
  if (!slot) return;
  var editor = document.createElement("span");
  editor.dataset.markerEditor = "1";
  editor._markerTrigger = button;
  var input = document.createElement("input");
  input.className = "ctl marker-note visible";
  input.type = "text";
  input.placeholder = slot.dataset.placeholder || "";
  input.setAttribute("aria-label", input.placeholder);
  var save = document.createElement("button");
  save.type = "button";
  save.className = "ctl";
  save.dataset.markerSave = "1";
  save.textContent = uiLabel("marker_save");
  var cancel = document.createElement("button");
  cancel.type = "button";
  cancel.className = "ctl";
  cancel.dataset.markerCancel = "1";
  cancel.textContent = uiLabel("modal_cancel");
  var feedback = document.createElement("span");
  feedback.className = "ctl-status";
  feedback.dataset.markerFeedback = "1";
  feedback.setAttribute("role", "status");
  feedback.setAttribute("aria-live", "polite");
  feedback.hidden = true;
  editor.append(input, save, cancel, feedback);
  slot.appendChild(editor);
  input.focus();
  async function submit() {
    if (editor.dataset.pending === "1") return;
    editor.dataset.pending = "1";
    save.disabled = input.disabled = cancel.disabled = true;
    save.setAttribute("aria-busy", "true");
    feedback.hidden = false;
    feedback.className = "ctl-status";
    feedback.textContent = uiLabel("marker_saving");
    var data = await markerApi({_action: "add", kind: button.dataset.markerKind,
      line: parseInt(button.dataset.line, 10), note: input.value.trim()});
    if (!editor.isConnected) return;
    delete editor.dataset.pending;
    save.disabled = input.disabled = cancel.disabled = false;
    save.removeAttribute("aria-busy");
    feedback.className = "ctl-status " + (data.ok ? "ok" : "err");
    feedback.textContent = data.ok ? uiLabel("marker_saved") :
      uiFormat("marker_save_failed", {reason: data.message || uiLabel("wizard_unknown_error")});
    if (data.ok) { save.disabled = true; input.disabled = true; }
    else input.focus();
  }
  save.addEventListener("click", submit);
  cancel.addEventListener("click", closeNoteField);
  input.addEventListener("keydown", function(event) {
    if (event.key === "Escape") { event.preventDefault(); closeNoteField(); }
    if (event.key === "Enter") { event.preventDefault(); submit(); }
  });
}

function setMarkerFilter(state) {
  document.querySelectorAll("#markers [data-marker-state]").forEach(function(row) {
    row.hidden = state !== "all" && row.dataset.markerState !== state;
  });
  document.querySelectorAll("[data-marker-filter]").forEach(function(button) {
    button.setAttribute("aria-pressed", String(button.dataset.markerFilter === state));
  });
}
if (document.getElementById("markers")) setMarkerFilter("open");

document.addEventListener("click", async function(event) {
  var filter = event.target.closest("[data-marker-filter]");
  if (filter) { setMarkerFilter(filter.dataset.markerFilter); return; }
  var add = event.target.closest("[data-marker-kind]");
  if (add) { openNoteField(add); return; }
  var action = event.target.closest("[data-marker-resolve], [data-marker-reopen], [data-marker-remove], [data-marker-remove-done]");
  if (!action || action.disabled) return;
  var kind = action.hasAttribute("data-marker-resolve") ? "resolve" :
    action.hasAttribute("data-marker-reopen") ? "reopen" :
    action.hasAttribute("data-marker-remove") ? "remove" : "remove-done";
  var payload = {_action: kind};
  var id = action.dataset.markerResolve || action.dataset.markerReopen || action.dataset.markerRemove;
  if (id) payload.id = id;
  if (kind === "remove" || kind === "remove-done") {
    var label = kind === "remove" ? "marker_remove" : "marker_remove_done";
    var selected = document.body.dataset;
    payload.project_token = selected.manuscriptProjectToken;
    payload.expected_source_sha256 = selected.manuscriptSourceSha256;
    var confirmed = await window.LixityComponents.confirmAction(uiLabel(label + "_confirm"), uiLabel(label));
    if (!confirmed || !action.isConnected || action.disabled ||
        selected.manuscriptProjectToken !== payload.project_token ||
        selected.manuscriptSourceSha256 !== payload.expected_source_sha256) return;
  }
  action.disabled = true;
  action.setAttribute("aria-busy", "true");
  var feedback = action.parentElement.querySelector("[data-marker-resolve-feedback]");
  if (!feedback) {
    feedback = document.createElement("span");
    feedback.dataset.markerResolveFeedback = "1";
    feedback.setAttribute("role", "status");
    feedback.setAttribute("aria-live", "polite");
    action.after(feedback);
  }
  feedback.textContent = uiLabel("marker_saving");
  var data = await markerApi(payload);
  action.removeAttribute("aria-busy");
  action.disabled = Boolean(data.ok);
  feedback.className = "ctl-status " + (data.ok ? "ok" : "err");
  feedback.textContent = data.ok ? uiLabel("marker_saved") :
    data.code === "stale-context" ? uiLabel("settings_stale_context") :
    uiFormat("marker_save_failed", {reason: data.message || uiLabel("wizard_unknown_error")});
});
var API = document.body.dataset.api || "";
function reportSiteExport(stage, details) {
  details = details || {};
  var receipt = {export_id:details.export_id || null, stage:stage, error_name:details.error_name || null};
  if (details.profile_count != null) receipt.profile_count = details.profile_count;
  if (details.http_status != null) receipt.http_status = details.http_status;
  if (receipt.error_name && window.LixityLog) window.LixityLog.error("Website export", receipt);
  window.LixityComponents.request(API + "/site-export-report", {
    method:"POST", headers:{"Content-Type":"application/json"},
    body:JSON.stringify(receipt), keepalive:true,
  }).then(function(response) {
    if (!response.ok && window.LixityLog) window.LixityLog.warn("Export receipt rejected", response.status);
  }).catch(function() {
    if (window.LixityLog) window.LixityLog.warn("Export receipt could not reach the application");
  });
}
var UI_LABELS = window.LixityLabels ? window.LixityLabels.all() : {};
var welcomeHero = document.getElementById("welcome-hero");
var welcomeDismiss = document.getElementById("welcome-dismiss");
var welcomeShow = document.getElementById("welcome-show");
if (welcomeHero && welcomeDismiss && welcomeShow) {
  var welcomeStorageKey = "lixity:welcome-dismissed";
  var welcomeWasDismissed = false;
  var welcomeInitiallyVisible = !welcomeHero.hidden;
  try { welcomeWasDismissed = localStorage.getItem(welcomeStorageKey) === "1"; } catch (_) { /* Storage may be unavailable. */ }
  function setWelcomeVisible(visible, focusTarget) {
    welcomeHero.hidden = !visible;
    welcomeShow.hidden = visible;
    welcomeShow.setAttribute("aria-expanded", String(visible));
    if (focusTarget) (visible ? welcomeDismiss : welcomeShow).focus();
  }
  setWelcomeVisible(welcomeInitiallyVisible && !welcomeWasDismissed, false);
  welcomeDismiss.addEventListener("click", function() {
    setWelcomeVisible(false, true);
    try { localStorage.setItem(welcomeStorageKey, "1"); } catch (_) { /* Keep this page usable without storage. */ }
  });
  welcomeShow.addEventListener("click", function() {
    setWelcomeVisible(true, true);
    try { localStorage.removeItem(welcomeStorageKey); } catch (_) { /* Keep this page usable without storage. */ }
  });
}
var reviewToggleBtn = document.getElementById("analysis-review-toggle");
var reviewBody = document.getElementById("analysis-review-body");
if (reviewToggleBtn && reviewBody) {
  var reviewHideKey = "lixity:hide-review-guide";
  var reviewHidden = false;
  try { reviewHidden = localStorage.getItem(reviewHideKey) === "1"; } catch (_) { /* ignore */ }
  function applyReviewVisibility(hidden) {
    reviewBody.hidden = hidden;
    reviewToggleBtn.setAttribute("aria-expanded", String(!hidden));
    reviewToggleBtn.textContent = hidden
      ? (reviewToggleBtn.getAttribute("data-show-label") || "Show")
      : (reviewToggleBtn.getAttribute("data-hide-label") || "Hide");
  }
  applyReviewVisibility(reviewHidden);
  reviewToggleBtn.addEventListener("click", function() {
    reviewHidden = !reviewBody.hidden;
    applyReviewVisibility(reviewHidden);
    try {
      if (reviewHidden) localStorage.setItem(reviewHideKey, "1");
      else localStorage.removeItem(reviewHideKey);
    } catch (_) { /* ignore */ }
  });
}
if (window.LixityIcons && typeof window.LixityIcons.svg === "function") {
  [
    ["btn-modal-new-project", "file-text"],
    ["btn-modal-open-project", "folder-open"],
    ["btn-site-export", "share-2"],
    ["welcome-show", "help-circle"]
  ].forEach(function (entry) {
    var el = document.getElementById(entry[0]);
    if (!el || el.querySelector(".lixity-icon-slot")) return;
    var slot = document.createElement("span");
    slot.className = "lixity-icon-slot";
    slot.setAttribute("aria-hidden", "true");
    slot.innerHTML = window.LixityIcons.svg(entry[1], { size: 15 });
    el.prepend(slot);
  });
}
(function initManuscriptPdf() {
  var form = document.getElementById("manuscript-pdf-form");
  if (!form) return;
  var layout = document.getElementById("manuscript-pdf-layout");
  var layoutDesc = document.getElementById("manuscript-pdf-layout-desc");
  var button = document.getElementById("manuscript-pdf-download");
  var status = document.getElementById("manuscript-pdf-status");
  var components = window.LixityComponents;
  var available = form.dataset.available === "true" && !!form.dataset.projectToken;
  var busy = false;
  var sample = document.getElementById("pdf-sample-only");
  var pages = document.getElementById("pdf-sample-pages");
  function syncSample() {
    var sheet = layout.value === "sheet";
    document.getElementById("manuscript-pdf-sample").hidden = !sheet;
    document.getElementById("pdf-sample-options").hidden = !sample.checked;
    sample.disabled = busy || !available || !sheet;
    pages.disabled = sample.disabled || !sample.checked;
  }
  function syncLayoutDescription() {
    syncSample();
    if (!layoutDesc || !layout) return;
    var text = uiLabel("manuscript_pdf_desc_" + layout.value);
    layoutDesc.textContent = text === "manuscript_pdf_desc_" + layout.value ? "" : text;
  }
  layout.addEventListener("change", syncLayoutDescription);
  sample.addEventListener("change", syncSample);
  form.addEventListener("input", () => components.setStatus(status, "", ""));
  syncLayoutDescription();
  function message(key, failed) {
    status.className = "ctl-status " + (failed ? "err" : "ok");
    status.textContent = uiLabel(key);
  }
  function pending(value) {
    busy = value;
    form.setAttribute("aria-busy", String(value));
    button.setAttribute("aria-busy", String(value));
    layout.disabled = button.disabled = value || !available;
    syncSample();
  }
  form.addEventListener("submit", async function(event) {
    event.preventDefault();
    if (busy || !available) return;
    var selected = layout.value;
    if (!Array.from(layout.options).some(function(option) { return option.value === selected && !option.disabled; })) return;
    var token = form.dataset.projectToken;
    var payload = {layout: selected, project_token: token};
    var path = form.getAttribute("action");
    var filename = "manuscript-" + selected + ".pdf";
    if (selected === "sheet" && sample.checked) {
      if (!pages.reportValidity()) return;
      payload.sample_pages = pages.valueAsNumber;
      payload.source_sha256 = document.body.dataset.manuscriptSourceSha256;
      filename = "manuscript-sample-" + payload.sample_pages + ".pdf";
    }
    function isCurrent() {
      return form.isConnected && token === form.dataset.projectToken && token === document.body.dataset.manuscriptProjectToken &&
        (!payload.sample_pages || payload.source_sha256 === document.body.dataset.manuscriptSourceSha256);
    }
    pending(true);
    message("manuscript_pdf_busy", false);
    try {
      var nativeSave = components.saveExport({path: path, method: "POST", payload: payload}, filename, isCurrent);
      if (nativeSave) {
        await nativeSave;
        if (isCurrent()) components.setStatus(status, "", "");
        return;
      }
      var response = await window.LixityComponents.request(path, {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify(payload)
      });
      var blob = await components.readPdfBlob(response);
      if (!isCurrent()) return;
      components.downloadBlob(blob, filename, 1000);
      message("manuscript_pdf_success", false);
    } catch (error) {
      if (!isCurrent()) return;
      if (error?.serverCode === "sample_too_long") {
        message("manuscript_pdf_sample_too_long", true);
        return;
      }
      message("manuscript_pdf_error", true);
      if (error?.serverMessage) status.textContent += " " + error.serverMessage;
    } finally {
      pending(false);
      if (!isCurrent()) components.setStatus(status, "", "");
    }
  });
  pending(false);
})();
(function initSiteExport() {
  var open = document.getElementById("btn-site-export");
  var dialog = document.getElementById("modal-site-export");
  if (!open || !dialog || window.LixitySite.readOnly) return;
  var form = document.getElementById("site-export-form");
  var research = document.getElementById("site-export-research");
  var sources = document.getElementById("site-export-sources");
  var mode = document.getElementById("site-export-mode");
  var profile = document.getElementById("site-export-profile");
  var profileState = document.getElementById("site-export-profile-state");
  var profileDraft = document.getElementById("site-export-profile-draft");
  var editProfiles = document.getElementById("site-export-edit-profiles");
  var cap = document.getElementById("site-export-max-chapter");
  var chapterSelection = document.getElementById("site-export-chapter-selection");
  var chapterChoices = document.getElementById("site-export-chapter-choices");
  var destination = document.getElementById("site-export-destination");
  var format = document.getElementById("site-export-format");
  var reviewLink = document.getElementById("site-export-review-link");
  var reviewAddress = document.getElementById("site-export-review-address");
  var sourceRevision = "";
  var analysisOptions = document.getElementById("site-export-analysis-options");
  var audioOption = document.getElementById("site-export-audio-option");
  var audio = document.getElementById("site-export-audio");
  var analysisChoices = ["chapters", "language", "full"].map(function(key) {
    return document.getElementById("site-export-analysis-" + key);
  });
  var downloadButton = document.getElementById("site-export-download");
  var checkButton = document.getElementById("site-export-check");
  var preflightResult = document.getElementById("site-export-preflight");
  var selectionSerial = 0;
  function invalidatePreflight() {
    selectionSerial++; preflightResult.hidden = true; preflightResult.replaceChildren();
  }
  form.addEventListener("change", invalidatePreflight);
  var status = document.getElementById("site-export-status");
  var token = document.body.dataset.manuscriptProjectToken;
  var busy = false;
  function savedProfiles() {
    return window.LixityPublicationSettings ? window.LixityPublicationSettings.savedProfiles() : {};
  }
  function updateProfiles() {
    var current = profile.value;
    var placeholder = mode.value === "reader" ? "publication_export_manuscript_only" : "publication_export_choose_profile";
    profile.replaceChildren(new Option(uiLabel(placeholder), ""));
    Object.entries(savedProfiles()).forEach(function(entry) { profile.add(new Option(entry[1].title, entry[0])); });
    if (Object.prototype.hasOwnProperty.call(savedProfiles(), current)) profile.value = current;
    else if (current) { cap.value = ""; sources.checked = false; analysisChoices.forEach(function(input) { input.checked = false; }); }
    sync();
  }
  cap.add(new Option(uiLabel("analysis_scope_all"), ""));
  cap.add(new Option(uiLabel("publication_before"), "0"));
  var chapters = document.getElementById("reader-chapter");
  if (chapters) Array.from(chapters.options).forEach(function(option) {
    var match = /^ch-(\d+)$/.exec(option.value);
    if (match) cap.add(new Option(uiFormat("publication_chapter", {number:Number(match[1])}), match[1]));
  });
  function loadChapterChoices() {
    sourceRevision = document.body.dataset.manuscriptSourceSha256 || "";
    chapterChoices.replaceChildren();
    var picker = document.getElementById("reader-chapter");
    if (!picker) return;
    var seen = new Set();
    Array.from(picker.options).forEach(function(option) {
      var match = /^ch-([1-9]\d*)$/.exec(option.value);
      if (!match || seen.has(match[1])) return;
      seen.add(match[1]);
      var label = document.createElement("label");
      var checkbox = document.createElement("input");
      checkbox.type = "checkbox"; checkbox.value = match[1];
      label.append(checkbox, document.createTextNode(option.textContent));
      chapterChoices.append(label);
    });
  }
  function selectedChapterNumbers() {
    return Array.from(chapterChoices.querySelectorAll("input:checked"), function(input) { return Number(input.value); });
  }
  function reviewFormat() {
    return mode.value === "chapters" && format.value === "review-share" && !destination.hidden;
  }
  function syncDestination() {
    var enabled = document.getElementById("set-collaboration-enabled")?.defaultChecked;
    var address = document.getElementById("set-collaboration-url")?.defaultValue;
    destination.hidden = !enabled || mode.value !== "chapters";
    if (destination.hidden) format.value = "zip";
    format.disabled = busy || destination.hidden;
    var isReviewShare = reviewFormat();
    document.getElementById("site-export-title").textContent = uiLabel(isReviewShare ? "collaboration_settings" : "site_export");
    document.getElementById("site-export-intro").hidden = isReviewShare;
    document.getElementById("site-export-scope").hidden = isReviewShare;
    document.getElementById("site-export-share-hint").hidden = !isReviewShare;
    var localDesktopAddress = Boolean(window.lixityDesktop && address?.startsWith("http://"));
    reviewAddress.hidden = !reviewFormat() || !localDesktopAddress;
    reviewAddress.textContent = reviewAddress.hidden ? "" : address;
    reviewLink.hidden = !reviewFormat() || !address || localDesktopAddress;
    if (reviewLink.hidden) reviewLink.removeAttribute("href");
    else reviewLink.href = address;
    downloadButton.textContent = uiLabel(reviewFormat() ? "collaboration_save" : "site_export_download");
  }
  function sync() {
    var selectedChapters = mode.value === "chapters";
    var curated = mode.value === "reader" || mode.value === "companion";
    var saved = savedProfiles(), count = Object.keys(saved).length;
    var editor = document.getElementById("site-publication-editor");
    var state = window.LixityPublicationSettings ? window.LixityPublicationSettings.state() : {invalid:true};
    var selected = !state.invalid && Object.prototype.hasOwnProperty.call(saved, profile.value);
    var manuscriptOnly = mode.value === "reader" && !profile.value;
    var ready = selectedChapters ? sourceRevision && selectedChapterNumbers().length > 0
      : !curated || manuscriptOnly || selected;
    var key = manuscriptOnly ? "publication_export_manuscript_only_hint" :
      state.invalid ? "publication_export_invalid_profiles" :
      !count ? "publication_export_no_profiles" : selected ? "publication_export_profile_hint" : "publication_export_choose_profile";
    profileState.textContent = uiLabel(key);
    profileDraft.textContent = uiLabel("publication_export_unsaved_profiles");
    profileDraft.hidden = !state.unsaved;
    mode.disabled = busy || !token;
    profile.disabled = busy || !token || !curated || !count || state.invalid;
    cap.disabled = busy || !token || !curated || !ready;
    editProfiles.disabled = busy || !editor || editor.disabled;
    editProfiles.textContent = uiLabel(!count ? "publication_export_create_profile" : "publication_export_edit_profiles");
    research.disabled = busy || !token || curated;
    downloadButton.disabled = busy || !token || !ready;
    checkButton.disabled = downloadButton.disabled;
    chapterSelection.hidden = !selectedChapters;
    chapterSelection.disabled = busy || !token || !selectedChapters;
    sources.disabled = busy || (curated ? !selected : !research.checked);
    analysisOptions.hidden = mode.value !== "reader";
    audioOption.hidden = mode.value !== "reader";
    audio.disabled = busy || !token || mode.value !== "reader";
    analysisChoices.forEach(function(input) { input.disabled = busy || !token || mode.value !== "reader"; });
    if (curated ? !selected : !research.checked) sources.checked = false;
    document.getElementById("site-export-publication-options").hidden = !curated;
    document.getElementById("site-export-research-option").hidden = mode.value !== "review";
    document.querySelector(".site-export-includes").hidden = selectedChapters;
    document.getElementById("site-export-note-warning").hidden = mode.value !== "review";
    if (mode.value !== "review") downloadButton.removeAttribute("aria-describedby");
    else downloadButton.setAttribute("aria-describedby", "site-export-note-warning");
    document.getElementById("site-export-scope").textContent = uiLabel("publication_export_scope_" + mode.value);
    syncDestination();
    form.setAttribute("aria-busy", String(busy));
  }
  function message(key, failed, reason) {
    status.className = "ctl-status " + (failed ? "err" : "ok");
    status.textContent = uiLabel(key) + (reason ? " " + reason : "");
  }
  function localizedLimitFailure(body) {
    var report = body && body.preflight;
    var categories = {
      research_record_bytes:"research", research_authored_revision_count:"research",
      research_response_count:"research", research_response_bytes:"research",
      prepared_data_bytes:"research", publication_bytes:"publication", bundle_bytes:"bundle"
    };
    if (!report || report.schema_version !== "lixity-site-preflight-error/1" ||
        report.ok !== false || report.complete !== false || report.files_written !== false ||
        !Object.prototype.hasOwnProperty.call(categories, report.limit)) return "";
    var category = categories[report.limit];
    var recovery = report.limit === "research_record_bytes" ? "site_export_limit_record_scope" :
      category === "research" ? "site_export_limit_scope" : "site_export_limit_" + category + "_scope";
    var details = document.createElement("details"), summary = document.createElement("summary");
    summary.textContent = uiLabel("site_export_limit_details");
    details.append(summary);
    var unit = Object.prototype.hasOwnProperty.call(report, "limit_bytes") ? "bytes" : "count";
    ["observed", "limit", "overflow"].forEach(function (key) {
      var value = report[key + "_" + unit];
      if (!Number.isSafeInteger(value) || value < 0) return;
      var line = document.createElement("p"); line.className = "ctl-note";
      var amount = new Intl.NumberFormat(document.documentElement.lang || "en").format(value);
      line.textContent = uiLabel("site_export_limit_" + key) + ": " + amount +
        (unit === "bytes" ? " B" : "");
      details.append(line);
    });
    preflightResult.replaceChildren(details); preflightResult.hidden = false;
    return uiLabel("site_export_limit_" + category) + " " + uiLabel(recovery) + " " + uiLabel("site_export_limit_incomplete");
  }
  function reportExport(exportId, stage, error) {
    var errorName = error ? (["AbortError", "NetworkError", "TypeError", "Error"].includes(error.name)
      ? error.name : "Other") : null;
    reportSiteExport(stage, {export_id:/^[0-9a-f]{32}$/.test(exportId) ? exportId : null, error_name:errorName});
  }
  function reportProfiles() {
    if (mode.value === "review" || mode.value === "chapters") return;
    var state = window.LixityPublicationSettings ? window.LixityPublicationSettings.state() : {invalid:true};
    var count = Object.keys(savedProfiles()).length;
    reportSiteExport(state.invalid ? "profiles_invalid" : !count ? "profiles_empty" :
      state.unsaved ? "profiles_unsaved" : "profiles_available", {profile_count:count});
  }
  function resetSelection() {
    mode.value = "chapters"; research.checked = sources.checked = audio.checked = false;
    loadChapterChoices();
    profile.value = cap.value = "";
    format.value = "zip";
    analysisChoices.forEach(function(input) { input.checked = false; });
  }
  function refreshContext() {
    var currentToken = document.body.dataset.manuscriptProjectToken || "";
    if (token === currentToken) return;
    token = currentToken; resetSelection(); invalidatePreflight();
    status.textContent = ""; status.className = "ctl-status"; updateProfiles();
  }
  new MutationObserver(refreshContext).observe(document.body, {
    attributes:true, attributeFilter:["data-manuscript-project-token"]
  });
  open.addEventListener("click", function() {
    if (open.disabled) return;
    invalidatePreflight();
    refreshContext();
    loadChapterChoices();
    status.textContent = ""; status.className = "ctl-status";
    updateProfiles(); dialog.showModal();
  });
  dialog.addEventListener("close", invalidatePreflight);
  mode.addEventListener("change", function() {
    research.checked = sources.checked = audio.checked = false;
    analysisChoices.forEach(function(input) { input.checked = false; });
    updateProfiles(); reportProfiles();
  });
  analysisChoices.forEach(function(input) {
    input.addEventListener("change", function() {
      if (!input.checked) return;
      if (input.value === "full") {
        analysisChoices.forEach(function(other) { if (other !== input) other.checked = false; });
      } else analysisChoices[2].checked = false;
    });
  });
  profile.addEventListener("change", function() { sources.checked = false; sync(); });
  document.addEventListener("lixity:site-publications-saved", function() {
    sources.checked = false; invalidatePreflight(); updateProfiles();
  });
  editProfiles.addEventListener("click", function() {
    dialog.close(); switchActiveView("project");
    var editor = document.getElementById("settings-site-publications");
    if (editor) {
      editor.open = true;
      var target = Object.keys(savedProfiles()).length ? editor.querySelector("summary") :
        editor.querySelector("[data-site-publication-add-profile]");
      if (target) {
        if (typeof scrollAndFlash === "function") scrollAndFlash(target, { block: "nearest" });
        target.focus({ preventScroll: true });
      }
    }
  });
  research.addEventListener("change", sync);
  chapterSelection.addEventListener("change", sync);
  format.addEventListener("change", sync);
  document.addEventListener("lixity:collaboration-settings-saved", function() {
    invalidatePreflight();
    sync();
  });
  reviewLink.addEventListener("click", function(event) {
    if (!window.lixityDesktop?.openExternalUrl) return;
    event.preventDefault();
    if (!reviewLink.hidden) window.lixityDesktop.openExternalUrl(reviewLink.href).catch(function() {
      message("collaboration_open_failed", true);
    });
  });
  async function saveReviewShare(payload, checking, current) {
    var filename = "lixity-review-share.json";
    var saved = !checking && window.LixityComponents.saveExport(
      {path: API + "/collaboration-share", method: "POST", payload:payload}, filename, current);
    if (saved) {
      var outcome = await saved;
      return current() && outcome?.saved ? "saved" : "cancelled";
    }
    var response = await window.LixityComponents.request(window.LixitySite.endpoint("collaboration-share"), {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify(checking ? {...payload, preflight:true} : payload)
    });
    if (!current()) return "cancelled";
    if (response.status === 409) return "stale";
    if (!response.ok || response.headers.get("Content-Type")?.split(";")[0] !== "application/json") {
      throw new Error("Review share unavailable");
    }
    if (checking) {
      var checked = await response.json();
      var report = checked.review_share;
      if (!current()) return "cancelled";
      if (!checked.ok || !Array.isArray(report?.chapter_numbers) || !Number.isSafeInteger(report.byte_length)) {
        throw new Error("Invalid review share receipt");
      }
      var line = document.createElement("p");
      line.className = "ctl-note";
      line.textContent = uiLabel("publication_export_chapters") + " · " + report.chapter_numbers.join(", ")
        + " · " + new Intl.NumberFormat(document.documentElement.lang || "en").format(report.byte_length) + " B";
      preflightResult.replaceChildren(line);
      preflightResult.hidden = false;
      return "checked";
    }
    var blob = await response.blob();
    var share = JSON.parse(await blob.text());
    if (!current()) return "cancelled";
    if (share.schema_version !== "lixity-collaboration-share/1" ||
        JSON.stringify(share.chapters?.map(chapter => chapter.number)) !== JSON.stringify(payload.chapter_numbers)) {
      throw new Error("Invalid review share response");
    }
    window.LixityComponents.downloadBlob(blob, filename, 1000);
    return "saved";
  }
  form.addEventListener("submit", async function(event) {
    event.preventDefault();
    refreshContext();
    if (downloadButton.disabled) return;
    var selectedChapters = mode.value === "chapters";
    var curated = mode.value === "reader" || mode.value === "companion";
    var payload = {project_token:token, include_research:!curated && research.checked,
      include_source_files:(curated || research.checked) && sources.checked};
    if (selectedChapters) {
      payload.mode = "reader";
      payload.chapter_numbers = selectedChapterNumbers();
      payload.expected_source_sha256 = sourceRevision;
    } else if (curated) {
      payload.mode = mode.value;
      if (profile.value) payload.publication_profile = profile.value;
      payload.max_chapter = cap.value === "" ? null : Number(cap.value);
      var analysisSections = analysisChoices.filter(function(input) { return input.checked; }).map(function(input) { return input.value; });
      if (mode.value === "reader" && analysisSections.length) payload.analysis_sections = analysisSections;
      if (mode.value === "reader" && audio.checked) payload.include_audio = true;
    }
    var checking = event.submitter === checkButton, requestToken = token;
    var review = reviewFormat();
    function sameExportContext() { return token === requestToken && document.body.dataset.manuscriptProjectToken === requestToken; }
    invalidatePreflight();
    var selectedSerial = selectionSerial;
    busy = true; sync(); message("site_export_busy");
    var reason = "";
    var failureKey = "site_export_network_error";
    var exportId = "", stage = "response_read";
    try {
      if (review) {
        failureKey = "collaboration_save_failed";
        var reviewResult = await saveReviewShare({
          project_token:token, expected_source_sha256:sourceRevision, chapter_numbers:selectedChapterNumbers()
        }, checking, function() { return sameExportContext() && selectedSerial === selectionSerial && dialog.open; });
        if (!sameExportContext() || selectedSerial !== selectionSerial || !dialog.open) return;
        if (reviewResult === "stale") message("collaboration_stale", true);
        else if (reviewResult === "saved") message("collaboration_saved");
        else status.textContent = "";
        return;
      }
      var nativeSave = !checking && window.LixityComponents.saveExport(
        {path: API + "/site-export", method: "POST", payload: payload},
        "lixity-reading-website.zip", sameExportContext
      );
      if (nativeSave) {
        stage = "download_start";
        failureKey = "site_export_download_error";
        var outcome = await nativeSave;
        if (!sameExportContext()) return;
        if (outcome && outcome.saved) {
          message("site_export_success");
        } else {
          status.textContent = "";
        }
        return;
      }
      var response = await window.LixityComponents.request(window.LixitySite.endpoint(checking ? "site-preflight" : "site-export"), {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify(payload),
      });
      if (!sameExportContext()) return;
      exportId = response.headers.get("X-Lixity-Export-ID") || "";
      if (!response.ok) {
        reason = "HTTP " + response.status;
        try {
          var body = await response.json();
          if (body && typeof body.message === "string" && body.message.trim()) reason = body.message;
          reason = localizedLimitFailure(body) || reason;
        }
        catch (_) { /* Preserve the HTTP status for non-JSON errors. */ }
        throw new Error("Website export unavailable");
      }
      if (checking) {
        var checked = await response.json(), report = checked && checked.preflight;
        if (!checked.ok || !report || report.schema_version !== "lixity-site-preflight/1" ||
            !report.sizes || !report.media || !Array.isArray(report.warnings)) throw new Error("Invalid export check");
        if (selectedSerial !== selectionSerial) return;
        function line(text) {
          var p = document.createElement("p"); p.className = "ctl-note"; p.textContent = text; preflightResult.appendChild(p);
        }
        function size(bytes) { return (bytes / (1024 * 1024)).toFixed(2) + " MiB"; }
        var htmlBytes = typeof report.sizes.total_html_bytes === "number" ? report.sizes.total_html_bytes : report.sizes.html_bytes;
        if (report.language) line(uiLabel("project_edition_language") + " · " + report.language);
        if (report.chapter_numbers) line(uiLabel("publication_export_chapters") + " · " + report.chapter_numbers.join(", "));
        else if (report.max_chapter != null) line(uiLabel("publication_export_cap") + " · " + report.max_chapter);
        line(uiFormat("site_preflight_sizes", {html:size(htmlBytes), zip:size(report.sizes.zip_bytes), total:size(report.sizes.total_bytes)}));
        line(uiFormat("site_preflight_media", {references:report.media.references, unavailable:report.media.unavailable,
          omitted:report.media.not_packaged, credits:report.media.missing_attribution, ordinary:report.media.ordinary_image_references}));
        if (report.full_dossiers?.length) {
          line(uiCountFormat("site_preflight_spoilers", report.full_dossiers.length, {chapter:report.max_chapter}));
          report.full_dossiers.forEach(entry => line(entry.title + " · " + uiFormat("publication_chapter", {number:entry.reveal_after_chapter})));
        }
        if (report.media.ordinary_image_locations?.length) {
          var references = document.createElement("details"), caption = document.createElement("summary");
          caption.textContent = uiLabel("image_reference_details");
          references.appendChild(caption);
          report.media.ordinary_image_locations.forEach(function(location) {
            var item = document.createElement("p");
            item.textContent = location.dossier_id + " · " + uiFormat("research_revision_number", {revision:location.revision}) +
              " · " + location.destination + " (×" + location.occurrences + ")";
            references.appendChild(item);
          });
          preflightResult.appendChild(references);
        }
        if (report.warnings.includes("large_html") || report.warnings.includes("large_zip")) line(uiLabel("site_preflight_large"));
        line(uiLabel("site_preflight_note")); preflightResult.hidden = false; status.textContent = "";
        return;
      }
      failureKey = "site_export_response_error";
      if ((response.headers.get("Content-Type") || "").split(";")[0].trim().toLowerCase() !== "application/zip") {
        reason = uiLabel(failureKey) + " (HTTP " + response.status + "; Content-Type: " +
          (response.headers.get("Content-Type") || "\u2014") + ")";
        throw new Error("Expected a ZIP response");
      }
      failureKey = "site_export_transfer_error";
      var blob = await response.blob();
      if (!sameExportContext()) return;
      stage = "zip_check";
      failureKey = "site_export_response_error";
      var magic = new Uint8Array(await blob.slice(0, 4).arrayBuffer());
      if (!sameExportContext()) return;
      if (blob.size < 22 || magic[0] !== 0x50 || magic[1] !== 0x4b ||
          !((magic[2] === 3 && magic[3] === 4) || (magic[2] === 5 && magic[3] === 6))) {
        reason = uiLabel(failureKey);
        throw new Error("Invalid ZIP response");
      }
      stage = "download_start";
      failureKey = "site_export_download_error";
      window.LixityComponents.downloadBlob(blob, "lixity-reading-website.zip", 1000);
      reportExport(exportId, "download_started");
      message("site_export_success");
    } catch (error) {
      if (!sameExportContext()) return;
      if (review) {
        if (dialog.open && selectedSerial === selectionSerial) {
          message(error?.status === 409 ? "collaboration_stale" : failureKey, true);
        }
        return;
      }
      reportExport(exportId, stage, error);
      if (!reason) {
        reason = localizedLimitFailure(error) || uiLabel(failureKey);
        if (!error?.preflight && Number.isInteger(error?.status)) reason += " (HTTP " + error.status + ")";
      }
      message("site_export_error", true, reason);
    }
    finally {
      busy = false; sync();
      // Some browsers move focus out of a modal when a programmatic download
      // starts. Restore a usable in-dialog focus only when it was actually lost.
      if (selectedSerial === selectionSerial && dialog.open &&
          (document.activeElement === document.body || document.activeElement === dialog)) {
        (checking ? checkButton : downloadButton).focus();
      }
    }
  });
  updateProfiles();
})();
(function initNdaDraft() {
  var form = document.getElementById("nda-draft-form");
  if (!form) return;
  var preview = document.getElementById("nda-draft-preview");
  var previewWrap = document.getElementById("nda-preview-wrap");
  var status = document.getElementById("nda-draft-status");
  var pdfButton = document.getElementById("nda-pdf-btn");
  var textButton = document.getElementById("nda-text-btn");
  var busy = false;
  var fields = ["name", "address", "project_name", "date", "place"];
  var dateInput = form.elements.namedItem("date");
  if (dateInput && !dateInput.value) {
    var today = new Date();
    dateInput.value = today.getFullYear() + "-" + String(today.getMonth() + 1).padStart(2, "0")
      + "-" + String(today.getDate()).padStart(2, "0");
  }

  function message(key, failed) {
    status.className = "ctl-status " + (failed ? "err" : "ok");
    status.textContent = uiLabel(key);
  }
  function pending(value) {
    busy = value;
    form.setAttribute("aria-busy", String(value));
    form.querySelectorAll("input, textarea, button").forEach(function(control) { control.disabled = value; });
  }
  async function generate(format, showPreview) {
    if (busy || !form.reportValidity()) return;
    var payload = {format: format};
    fields.forEach(function(key) { payload[key] = form.elements.namedItem(key).value.trim(); });
    var missing = fields.find(function(key) { return key !== "address" && !payload[key]; });
    if (missing) {
      message("nda_draft_required", true);
      form.elements.namedItem(missing).focus();
      return;
    }
    pending(true);
    message("nda_draft_working", false);
    var reason = "";
    try {
      var response = await window.LixityComponents.request(API + "/nda-draft", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify(payload)
      });
      if (!response.ok) {
        try {
          var errorBody = await response.json();
          if (typeof errorBody.message === "string") reason = errorBody.message;
        } catch (_) { /* Keep the localized failure message. */ }
        throw new Error("NDA draft unavailable");
      }
      var contentType = response.headers.get("Content-Type") || "";
      if (!contentType.startsWith(format === "pdf" ? "application/pdf" : "text/plain")) {
        throw new Error("NDA draft unavailable");
      }
      if (showPreview) {
        preview.textContent = await response.text();
        previewWrap.hidden = false;
        message("nda_draft_ready", false);
      } else {
        var downloaded = await window.LixityComponents.downloadBlob(await response.blob(), format === "pdf" ? "nda.pdf" : "nda.txt", 1000);
        if (downloaded) message("nda_draft_downloaded", false);
        else status.textContent = "";
      }
    } catch (_) {
      // Neither submitted personal details nor returned agreement text are logged.
      message("nda_draft_failed", true);
      if (reason) status.textContent += " " + reason;
    } finally { pending(false); }
  }
  form.addEventListener("submit", function(event) {
    event.preventDefault();
    generate("text", true);
  });
  form.addEventListener("input", function() {
    preview.textContent = "";
    previewWrap.hidden = true;
    status.textContent = "";
  });
  pdfButton.addEventListener("click", function() { generate("pdf", false); });
  textButton.addEventListener("click", function() { generate("text", false); });
  pending(false);
})();
var settingsForm = document.getElementById("settings-form");
var locationMode = document.getElementById("set-location-mode");
var locationNames = document.getElementById("set-location-names");
if (locationMode && locationNames) {
  locationMode.addEventListener("change", function() {
    locationNames.disabled = locationMode.value !== "names";
    document.getElementById("location-names-field").hidden = locationNames.disabled;
    locationNames.setCustomValidity("");
  });
  locationNames.addEventListener("input", function() { locationNames.setCustomValidity(""); });
}
function thresholdValue(field) {
  if (field.type === "number") return field.valueAsNumber;
  return field.dataset.thresholdKey === "flag_min_severity" ? Number(field.value) : field.value;
}
if (settingsForm) {
  var presetSelect = document.getElementById("set-threshold-preset");
  var presets = JSON.parse(presetSelect.dataset.presets);
  var thresholdFields = Array.from(settingsForm.querySelectorAll("[data-threshold-key]"));
  function syncThresholdPreset() {
    var matched = Object.keys(presets).find(function(name) {
      return thresholdFields.every(function(field) {
        return thresholdValue(field) === presets[name][field.dataset.thresholdKey];
      });
    });
    presetSelect.value = matched || "custom";
  }
  presetSelect.addEventListener("change", function() {
    var chosen = presets[presetSelect.value];
    if (!chosen) return;
    thresholdFields.forEach(function(field) {
      field.value = String(chosen[field.dataset.thresholdKey]);
      field.setCustomValidity("");
    });
  });
  thresholdFields.forEach(function(field) {
    field.addEventListener("input", syncThresholdPreset);
    field.addEventListener("change", syncThresholdPreset);
  });
  var nameButton = settingsForm.querySelector("[data-word-names]");
  if (nameButton) nameButton.addEventListener("click", function() {
    addFrequentNames(settingsForm.querySelector("#set-hidden-words"), JSON.parse(nameButton.dataset.wordNames));
  });
  var starterChoice = settingsForm.querySelector("#set-starters");
  if (starterChoice) starterChoice.addEventListener("change", function() {
    settingsForm.querySelector("#starter-editor").hidden = starterChoice.value !== "custom";
  });
  settingsForm.addEventListener("input", function() {
    settingsForm.querySelectorAll("input, #set-language").forEach(function(input) { input.setCustomValidity(""); });
  });
  settingsForm.addEventListener("submit", function(event) {
    event.preventDefault();
    submitSettings();
  });
  document.getElementById("settings-reset").addEventListener("click", function() {
    settingsForm.querySelectorAll("[data-default]").forEach(function(input) {
      input.value = input.dataset.default;
      input.setCustomValidity("");
    });
    document.getElementById("settings-thresholds").open = true;
    syncThresholdPreset();
  });
}
var fdrFilter = document.getElementById("heatmap-fdr-only");
if (fdrFilter) {
  fdrFilter.addEventListener("change", function() {
    if (window.LixityAnalysisScope) { window.LixityAnalysisScope.apply(); return; }
    var visible = 0;
    document.querySelectorAll("#heatmap tbody tr[data-fdr-count]").forEach(function(row) {
      row.hidden = fdrFilter.checked && Number(row.dataset.fdrCount) === 0;
      if (!row.hidden) visible++;
    });
    document.getElementById("heatmap-empty").hidden = visible > 0;
  });
  fdrFilter.disabled = false;
}
var projectSelectionRevision = 0;
async function runAction(action, payload, button, canReload, acceptResponse, workspaceFragment = "") {
  var selectionRevision = ["project-open", "project-create", "load"].includes(action) ? ++projectSelectionRevision : null;
  var savingSettings = action === "settings";
  var status = document.getElementById(savingSettings ? "settings-save-status" : "ctl-status");
  var {setStatus, setButtonPending} = window.LixityComponents;
  setStatus(status, uiLabel(savingSettings ? "settings_applying" : "editor_loading"), "loading");
  setButtonPending(button, true);
  var url = API + "/" + action;
  try {
    var res = await window.LixityComponents.request(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload || {})
    });
    var data = await res.json();
    if (!res.ok) data.ok = false;
    if (acceptResponse && !acceptResponse()) return data;
    var message = data.message;
    if (savingSettings) {
      if (data.ok) message = uiLabel("settings_applied");
      else if (data.code === "stale-context") message = uiLabel("settings_stale_context");
      else if (data.code === "invalid-language") message = uiLabel("settings_invalid_language");
    }
    setStatus(status, message, data.ok === true, {prefix: !savingSettings});
    if (data.ok && data.reload) {
      setTimeout(function () { if (!canReload || canReload()) {
        if (typeof data.workspace_url === "string" && /^\/w\/[a-f0-9]{32}\/$/.test(data.workspace_url)) {
          if (selectionRevision === projectSelectionRevision) location.assign(data.workspace_url + workspaceFragment);
        }
        else location.reload();
      } }, 1200);
    }
    return data;
  } catch (err) {
    if (acceptResponse && !acceptResponse()) return {ok: false, message: String(err)};
    LixityLog.error("runAction (" + action + ") error:", err);
    setStatus(status, savingSettings ? uiLabel("settings_connection_failed") : String(err), false, {prefix: !savingSettings});
    return { ok: false, message: String(err) };
  } finally {
    setButtonPending(button, false);
  }
}
function corpusNumber(text, decimalShift) {
  if (!text) return NaN;
  if (!decimalShift) return Number(text);
  // Move the decimal point before converting. Dividing an already rounded
  // percentage can move an inclusive cutoff by one representable value.
  var [digits, exponent = "0"] = text.toLowerCase().split("e");
  return Number(digits + "e" + (Number(exponent) - decimalShift));
}
function settingsSnapshot(settings) {
  // Keep unnamed checkboxes distinct even when several share an empty ID.
  return JSON.stringify(Array.from(settings.querySelectorAll("input, textarea, select"), function(field) {
    return [field.id, snapshotFieldValue(field)];
  }));
}

function collectProjectDefaults(settings, payload) {
  var submitted = new Map();
  function record(group, key, value) {
    payload[key] = value;
    submitted.set(group, JSON.stringify(value));
  }
  var dossierDrafts = settings.querySelector("[data-dossier-drafts-key]");
  if (dossierDrafts) {
    var draftSettings = Object.fromEntries(Array.from(dossierDrafts.querySelectorAll("[data-dossier-drafts-field]"), function(field) {
      return [field.dataset.dossierDraftsField, field.type === "checkbox" ? field.checked : field.valueAsNumber];
    }));
    var initialDraftSettings = JSON.parse(dossierDrafts.dataset.initial);
    if (Object.keys(draftSettings).some(function(key) { return draftSettings[key] !== initialDraftSettings[key]; })) {
      record(dossierDrafts, dossierDrafts.dataset.dossierDraftsKey, draftSettings);
    }
  }
  var excerptSettings = settings.querySelector("[data-excerpt-key]");
  if (excerptSettings) {
    var excerptValue = {
      context: Number(excerptSettings.querySelector('[data-excerpt-field="context"]').valueAsNumber),
      marks: Array.from(excerptSettings.querySelectorAll("[data-excerpt-mark]:checked"), function(field) {
        return field.dataset.excerptMark;
      }),
      marker_states: ["open"].concat(Array.from(excerptSettings.querySelectorAll("[data-excerpt-state]:checked"), function(field) {
        return field.dataset.excerptState;
      })),
      format: excerptSettings.querySelector('[data-excerpt-field="format"]').value,
      evidence: excerptSettings.querySelector('[data-excerpt-field="evidence"]').checked
    };
    var initialExcerpt = JSON.parse(excerptSettings.dataset.initial || "{}");
    var excerptChanged = excerptValue.context !== initialExcerpt.context ||
      excerptValue.format !== initialExcerpt.format || excerptValue.evidence !== initialExcerpt.evidence ||
      JSON.stringify(excerptValue.marks) !== JSON.stringify(initialExcerpt.marks) ||
      JSON.stringify(excerptValue.marker_states) !== JSON.stringify(initialExcerpt.marker_states);
    if (excerptChanged) record(excerptSettings, excerptSettings.dataset.excerptKey, excerptValue);
  }
  var genreCorridor = settings.querySelector("#set-genre-corridor");
  if (genreCorridor && genreCorridor.value !== genreCorridor.dataset.initial) {
    payload.genre_corridor = genreCorridor.value || null;
    submitted.set(genreCorridor, genreCorridor.value);
  }
  return submitted;
}

function addFrequentNames(field, names) {
  function key(word) { return word.normalize("NFC").toLowerCase(); }
  var existing = new Set(wordListValues(field).map(key));
  var additions = names.filter(function(name) { return !existing.has(key(name)); });
  if (additions.length) {
    field.value = [field.value.trimEnd(), ...additions].filter(Boolean).join("\n");
    field.dispatchEvent(new Event("input", {bubbles:true}));
  }
  field.focus({preventScroll:true});
  field.scrollIntoView({block:"center", behavior:"instant"});
}

function wordListValues(field) {
  return field.value.normalize("NFC").split(/[,\s]+/u).filter(Boolean);
}

function collectStarterChanges(settings, choice, payload, submitted) {
  var field = settings.querySelector("#set-starter-words");
  var custom = choice.value === "custom";
  if (choice.value === choice.dataset.initial && (!custom || field.value === (field.dataset.initial ?? field.defaultValue))) return;
  var value = choice.value === "1";
  if (custom) {
    value = wordListValues(field);
    submitted.set(field, field.value);
  } else if (choice.dataset.initial === "custom") {
    value = JSON.parse(choice.dataset.presets)[choice.value];
  }
  submitted.set(choice, choice.value);
  payload.starter_preset = {[choice.dataset.language]: value};
}

function collectCorpusChanges(settings, payload) {
  var submittedCorpusFields = new Map();
  settings.querySelectorAll("[data-corpus-field]").forEach(function(field) {
    var shift = Number(field.dataset.decimalShift);
    var value = corpusNumber(field.value, shift);
    if (shift && value === 0 && field.validity.valid) field.setCustomValidity(uiLabel("settings_bound_error"));
    if (value !== corpusNumber(field.dataset.initial, shift)) {
      payload[field.dataset.corpusField] = value;
      submittedCorpusFields.set(field, field.value);
    }
  });
  var starters = settings.querySelector("#set-starters");
  if (starters) collectStarterChanges(settings, starters, payload, submittedCorpusFields);
  var hidden = settings.querySelector("#set-hidden-words");
  if (hidden && hidden.value !== (hidden.dataset.initial ?? hidden.defaultValue)) {
    payload.frequent_word_exclusions = {
      ...JSON.parse(settings.dataset.wordExclusions), [settings.dataset.wordLanguage]: wordListValues(hidden)
    };
    submittedCorpusFields.set(hidden, hidden.value);
  }
  return submittedCorpusFields;
}

function validateSettingsNumbers(settings) {
  var mild = document.getElementById("set-z-mild");
  var strong = document.getElementById("set-z-strong");
  settings.querySelectorAll("input[type=number]").forEach(function(input) {
    var value = input.valueAsNumber;
    var excluded = (input.dataset.minExclusive === "true" && value <= Number(input.min)) ||
      (input.dataset.maxExclusive === "true" && value >= Number(input.max));
    input.setCustomValidity(excluded ? input.dataset.boundError || input.title || uiLabel("settings_bound_error") : "");
  });
  strong.setCustomValidity(strong.valueAsNumber < mild.valueAsNumber
    ? document.getElementById("settings-order-error").textContent : "");
  settings.querySelectorAll("[data-order-error]").forEach(function(group) {
    var ordered = Array.from(group.querySelectorAll("[data-ascending]"));
    ordered.slice(1).forEach(function(field, index) {
      if (field.validity.valid && ordered[index].valueAsNumber >= field.valueAsNumber) {
        field.setCustomValidity(group.dataset.orderError);
      }
    });
  });
}

function collectLocationChanges(payload) {
  if (locationMode && locationMode.value) {
    var configured = locationNames.value.split("\n").map(function(name) { return name.trim(); }).filter(Boolean);
    var searchNames = locationMode.value === "names";
    var limit = Number(locationNames.dataset.nameLimit);
    var lengthInvalid = configured.some(function(name) { return Array.from(name).length > limit; });
    locationNames.setCustomValidity(!searchNames ? "" : !configured.length ? uiLabel("settings_location_names_empty") :
      lengthInvalid ? uiFormat("settings_location_names_limit", {limit: limit}) : "");
    var places = searchNames ? configured : locationMode.value === "off" ? [] : locationMode.value;
    if (JSON.stringify(places) !== locationMode.dataset.initial) payload.locations = places;
  }
}

function validateSettingsForm(settings, payload) {
  if (!settings.checkValidity()) {
    if (Object.prototype.hasOwnProperty.call(payload, "site_publications")) {
      reportSiteExport("profiles_invalid", {error_name:"Error"});
    }
    var invalid = settings.querySelector("input:invalid, select:invalid, textarea:invalid");
    for (var ancestor = invalid && invalid.parentElement; ancestor && ancestor !== settings; ancestor = ancestor.parentElement) {
      if (ancestor.tagName === "DETAILS") ancestor.open = true;
    }
    settings.reportValidity();
    return false;
  }
  return true;
}

async function submitSettings() {
  var settings = document.getElementById("settings-form");
  if (!settings) return;
  var button = settings.querySelector('[data-action="settings"]');
  if (button.disabled) return;
  var payload = {};
  validateSettingsNumbers(settings);
  if (window.LixityRegisterSettings) Object.assign(payload, window.LixityRegisterSettings.readChanges());
  if (window.LixityPublicationSettings) Object.assign(payload, window.LixityPublicationSettings.readChanges());
  var submittedCorpusFields = collectCorpusChanges(settings, payload);
  var language = settings.querySelector("#set-language");
  var changingLists = payload.starter_preset || payload.frequent_word_exclusions;
  language.setCustomValidity(changingLists && language.value !== "auto" && language.value !== settings.dataset.wordLanguage
    ? uiLabel("settings_language_lists_separate") : "");
  var submittedGroups = collectProjectDefaults(settings, payload);
  collectLocationChanges(payload);
  if (!validateSettingsForm(settings, payload)) return;
  payload.language = document.getElementById("set-language").value;
  var title = document.getElementById("set-title");
  if (title.value !== settings.dataset.titleInitial) payload.title = title.value;
  settings.querySelectorAll("[data-threshold-key]").forEach(function(field) {
    payload[field.dataset.thresholdKey] = thresholdValue(field);
  });
  var breaks = document.getElementById("set-preserve-breaks");
  if (breaks && breaks.checked !== breaks.defaultChecked) payload.preserve_line_breaks = breaks.checked;
  var collaborationEnabled = document.getElementById("set-collaboration-enabled");
  var collaborationUrl = document.getElementById("set-collaboration-url");
  if (collaborationEnabled && (collaborationEnabled.checked !== collaborationEnabled.defaultChecked
      || collaborationUrl.value.trim() !== collaborationUrl.defaultValue)) {
    payload.collaboration = {enabled:collaborationEnabled.checked, review_url:collaborationUrl.value.trim()};
  }
  var author = document.getElementById("set-author-name");
  var authorEnabled = author && author.dataset.authorSettingEnabled === "true";
  if (authorEnabled && author.value.trim() !== settings.dataset.authorInitial) {
    payload.author_name = author.value.trim();
    author.disabled = true;
  }
  var publication = {};
  settings.querySelectorAll("[data-publication-key]").forEach(function(field) {
    publication[field.dataset.publicationKey] = field.type === "checkbox" ? field.checked : field.value;
  });
  var initialPublication = JSON.parse(settings.dataset.publicationInitial || "{}");
  var samePublication = Object.keys(publication).every(function(key) { return publication[key] === initialPublication[key]; });
  if (settings.dataset.publicationEditable === "true" && !samePublication) payload.publication = publication;
  var submittedToken = settings.dataset.projectToken || "";
  var acceptedToken = submittedToken;
  if (submittedToken) payload.project_token = submittedToken;
  var saveDefaults = document.getElementById("set-save-analysis-defaults");
  if (saveDefaults && !saveDefaults.disabled && saveDefaults.checked) payload.save_analysis_defaults = true;
  var submitted = settingsSnapshot(settings);
  function sameContext() { return settings.isConnected && settings.dataset.projectToken === acceptedToken; }
  function unchanged() { return sameContext() && settingsSnapshot(settings) === submitted; }
  try {
    var result = await runAction("settings", payload, button, unchanged, sameContext);
    if (result.ok && sameContext()) {
      var syncedTokens = window.LixityComponents.syncProjectTokens(result, {settingsForm: settings});
      if (syncedTokens.projectToken) acceptedToken = syncedTokens.projectToken;
      if (Object.prototype.hasOwnProperty.call(payload, "title")) settings.dataset.titleInitial = payload.title;
      if (Object.prototype.hasOwnProperty.call(payload, "author_name")) settings.dataset.authorInitial = payload.author_name;
      if (Object.prototype.hasOwnProperty.call(payload, "locations")) locationMode.dataset.initial = JSON.stringify(payload.locations);
      if (breaks && Object.hasOwn(payload, "preserve_line_breaks")) breaks.defaultChecked = payload.preserve_line_breaks;
      if (payload.collaboration) {
        collaborationEnabled.defaultChecked = payload.collaboration.enabled;
        collaborationUrl.defaultValue = payload.collaboration.review_url;
        document.dispatchEvent(new Event("lixity:collaboration-settings-saved"));
      }
      submittedCorpusFields.forEach(function(value, field) { field.dataset.initial = value; });
      submittedGroups.forEach(function(value, field) { field.dataset.initial = value; });
      if (payload.publication) settings.dataset.publicationInitial = JSON.stringify(payload.publication);
      if (payload.register_profiles && window.LixityRegisterSettings) window.LixityRegisterSettings.accepted({
        register_profiles: payload.register_profiles, chapter_registers: payload.chapter_registers
      });
      if (Object.prototype.hasOwnProperty.call(payload, "site_publications") && window.LixityPublicationSettings) {
        window.LixityPublicationSettings.accepted(payload.site_publications);
      }
    }
    return result;
  }
  finally { if (authorEnabled) author.disabled = false; }
}
document.querySelectorAll("[data-action]").forEach(function (btn) {
  btn.addEventListener("click", function () {
    if (btn.disabled || btn.dataset.payload === "settings") return;
    var payload = {};
    if (btn.dataset.payload === "format") {
      payload.format = document.getElementById("fmt").value;
    }
    if (btn.dataset.payload === "load") {
      var input = document.getElementById("ms-file");
      if (!input.files || !input.files.length) {
        manuscriptFileError();
        return;
      }
      var file = input.files[0];
      if (!supportedManuscriptFile(file)) { manuscriptFileError(); return; }
      var {setStatus, setButtonPending} = window.LixityComponents;
      setButtonPending(btn, true);
      setStatus("ctl-status", uiLabel("research_ingesting_reading"), "loading");
      var reader = new FileReader();
      reader.onload = function () {
        runAction("load", { name: file.name, content: reader.result }, btn);
      };
      reader.onerror = reader.onabort = function () {
        manuscriptFileError("manuscript_read_failed");
        setButtonPending(btn, false);
      };
      try { reader.readAsText(file); }
      catch (_) { reader.onerror(); }
      return;
    }
    runAction(btn.dataset.action, payload, btn);
  });
});

function syncSelectPills(selectId) {
  var select = document.getElementById(selectId);
  if (!select) return;
  document.querySelectorAll('[data-sync-select="' + selectId + '"] button[data-value]').forEach(function (btn) {
    btn.setAttribute("aria-pressed", String(btn.dataset.value === select.value));
    btn.disabled = Boolean(select.disabled);
  });
}

(function initSelectPillGroups() {
  var groups = document.querySelectorAll("[data-sync-select]");
  if (!groups.length) return;
  var boundSelects = new Set();
  groups.forEach(function (group) {
    var selectId = group.dataset.syncSelect;
    var select = document.getElementById(selectId);
    if (!select) return;
    group.addEventListener("click", function (event) {
      var btn = event.target.closest("button[data-value]");
      if (!btn || btn.disabled || select.disabled) return;
      if (select.value !== btn.dataset.value) {
        select.value = btn.dataset.value;
        select.dispatchEvent(new Event("change", { bubbles: true }));
      }
      syncSelectPills(selectId);
    });
    if (!boundSelects.has(selectId)) {
      boundSelects.add(selectId);
      select.addEventListener("change", function () { syncSelectPills(selectId); });
      new MutationObserver(function () { syncSelectPills(selectId); })
        .observe(select, { attributes: true, attributeFilter: ["disabled"] });
    }
    syncSelectPills(selectId);
  });

  var scopeStatus = document.getElementById("analysis-scope-status");
  if (scopeStatus) {
    new MutationObserver(function () {
      syncSelectPills("analysis-scope-register");
      syncSelectPills("analysis-scope-pov");
    }).observe(scopeStatus, { childList: true, characterData: true, subtree: true });
  }

})();

// Use the reader's own text, stopping at a structural break or a missing paragraph.
(function setupDialoguePreview() {
  var preview = document.querySelector(".dialogue-preview");
  if (!preview) return;
  var panel = document.querySelector(preview.parentElement.querySelector("a[data-jump]").dataset.jump);
  var lines = [];
  while (panel?.matches(".ptext") && lines.length < Number(preview.dataset.count)) {
    var text = paragraphContent[panel.id]?.[0];
    if (!text) break;
    var line = document.createElement("p");
    line.textContent = text;
    lines.push(line);
    panel = panel.nextElementSibling;
  }
  if (lines.length < 2) return;
  var later = preview.querySelector("input");
  preview.querySelector("#dialogue-opening").append(...lines);
  lines[0].hidden = later.checked;
  later.addEventListener("change", function() { lines[0].hidden = later.checked; });
  preview.hidden = false;
})();

// Zotero catalogue results as components on the vendored Preact + HTM stack.
//
// The first panel migrated to the component layer (docs/ARCHITECTURE.md, "UI
// stack"). DOM classes and data-* attributes stay stable: the delegated
// click handlers and the browser suites keep working unchanged, and the
// component renders only.
(function () {
  "use strict";
  var html = LixityComponents.html;

  function catalogueHref(library, key) {
    if (!/^[A-Z0-9]{8}$/.test(key || "") || !/^(users\/\d+|groups\/[1-9]\d*)$/.test(library || "")) return null;
    var prefix = library.startsWith("groups/") ? library : "library";
    return "zotero://select/" + prefix + "/items/" + key;
  }

  function CatalogueLink(props) {
    var href = catalogueHref(props.library, props.itemKey);
    if (!href) return null;
    return html`<a class="research-zotero-link" href=${href} title=${uiLabel("zotero_open")}>${uiLabel("zotero_open")} ↗</a>`;
  }

  function typeText(data) {
    return data.itemType === "attachment"
      ? (data.contentType || "")
      : (uiLabel("zotero_type") + ": " + (data.itemType || ""));
  }

  function ParentCard(props) {
    var parent = props.item.data || {};
    var tags = (parent.tags || []).map(function (tag) { return tag.tag; }).filter(Boolean);
    return html`<div class="research-card research-zotero-parent">
      <div class="research-card-header">
        <span class="research-card-title">${parent.title || props.item.key}</span>
        <span class="ctl-note" title=${uiLabel("zotero_type_help")}>${uiLabel("zotero_type") + ": " + (parent.itemType || "")}</span>
      </div>
      ${parent.date ? html`<div class="ctl-note">${parent.date}</div>` : null}
      ${tags.length ? html`<div class="research-tags">${tags.map(function (tag) {
        return html`<button key=${tag} type="button" class="research-tag" data-zotero-tag=${tag}
          title=${uiLabel("zotero_tag_filter")}>${tag}</button>`;
      })}</div>` : null}
      <p class="ctl-note">${uiLabel("zotero_external_note")}</p>
      <div class="row"><${CatalogueLink} library=${props.library} itemKey=${props.item.key} /></div>
    </div>`;
  }

  function ItemCard(props) {
    var data = props.item.data || {};
    var capture = props.item.capture;
    var supported = ["application/pdf", "text/plain", "text/markdown", "image/png", "image/jpeg"].includes(data.contentType) &&
      ["imported_file", "imported_url", "linked_file"].includes(data.linkMode);
    var changed = capture && (capture.attachment_version !== props.item.version ||
      (props.parent && capture.item_version !== props.parent.version));
    var isAttachment = data.itemType === "attachment";
    return html`<div class="research-card">
      <div class="research-card-header">
        <span class="research-card-title">${data.title || props.item.key}</span>
        <span class="ctl-note" title=${isAttachment ? null : uiLabel("zotero_type_help")}>${typeText(data)}</span>
      </div>
      ${capture ? html`<p class="ctl-note">${uiLabel(changed ? "zotero_metadata_changed" : "zotero_linked")}</p>` : null}
      ${data.itemType === "note" ? html`<p class="ctl-note">${uiLabel("zotero_note_hint")}</p>` : null}
      <div class="row">
        ${isAttachment
          ? (supported && props.serverId
              ? html`<button type="button" class="ctl primary" data-zotero-capture=${props.index}>${uiLabel(capture ? "zotero_refresh" : "zotero_capture")}</button>`
              : html`<span class="ctl-note">${uiLabel("zotero_media")}</span>`)
          : html`<button type="button" class="ctl" data-zotero-item=${props.index}>${uiLabel("research_view_details")}</button>`}
        <${CatalogueLink} library=${props.library} itemKey=${props.item.key} />
      </div>
    </div>`;
  }

  function Results(props) {
    if (props.message) return html`<p class="ctl-note">${props.message}</p>`;
    return html`<div class="research-zotero-results">
      ${props.item ? html`<${ParentCard} item=${props.item} library=${props.library} />` : null}
      ${props.items.map(function (item, index) {
        return html`<${ItemCard} key=${item.key || index} item=${item} index=${index}
          library=${props.library} parent=${props.item} serverId=${props.serverId} />`;
      })}
      ${props.item && !props.items.length
        ? html`<p class="ctl-note">${uiLabel("zotero_no_attachments")}</p>` : null}
      ${props.next
        ? html`<button type="button" class="ctl" id="r-zotero-more">${uiLabel("zotero_more")}</button>` : null}
    </div>`;
  }

  window.LixityZoteroResults = {
    render: function (host, model) {
      LixityComponents.mount(host, html`<${Results} ...${model} />`);
    },
    clear: function (host) {
      LixityComponents.unmount(host);
    },
  };
})();

// Research record cards (sources, dossiers, claims, decisions) as components.
//
// Part of the component layer documented in docs/ARCHITECTURE.md ("Stateful
// panels"). Callers build a plain item model; this file renders. DOM classes
// and data-* hooks stay identical to the previous string renderer, so the
// delegated handlers, filters and browser suites keep working.
//
// Cards are keyed through `item.key`; callers pass the serialized record for
// sources, dossiers and claims, matching the previous renderer's identity
// check: an unchanged record is patched in place, so an open details element
// and manually loaded content survive a refresh; a changed record gets a
// fresh card, dropping stale content. Decisions pass a per-refresh key
// because their impact panel loads on demand and could keep stale state.
(function () {
  "use strict";
  var html = LixityComponents.html;

  function excerptText(value, title) {
    // API excerpts may end inside a fenced block. Keep the saved text untouched
    // and take the first prose block rather than flattening the table of contents.
    var prose = value.replace(/```[\s\S]*?(?:```|$)/g, "");
    var preview = document.createElement("div");
    preview.innerHTML = renderSafeMarkdown(prose);
    preview.querySelectorAll("br").forEach(function(breakNode) {
      breakNode.replaceWith(document.createTextNode(" "));
    });
    function plain(node) { return node.textContent.replace(/\s+/g, " ").trim(); }
    var name = (title || "").trim().toLocaleLowerCase();
    for (var block of preview.querySelectorAll(":scope > :is(p, ul, ol, blockquote)")) {
      var lines = block.matches("ul, ol") ? Array.from(block.children, plain) : [plain(block)];
      var text = lines.filter(function(line) { return line && line.toLocaleLowerCase() !== name; }).join(" ");
      if (text) return text;
    }
    return "";
  }

  function CatalogueLink(props) {
    if (window.LixitySite.readOnly) return null;
    var key = props.itemKey || "";
    var library = props.library || "";
    if (!/^[A-Z0-9]{8}$/.test(key) || !/^(users\/\d+|groups\/[1-9]\d*)$/.test(library)) return null;
    var prefix = library.startsWith("groups/") ? library : "library";
    return html`<a class="research-zotero-link" href=${"zotero://select/" + prefix + "/items/" + key}
      title=${uiLabel("zotero_open")}>${uiLabel("zotero_open")} ↗</a>`;
  }

  function Tag(props) {
    if (props.interactive) {
      return html`<button type="button" class="research-tag" data-filter-tag=${props.value}
        aria-pressed="false" title=${uiLabel("research_filter_tag")}>${props.value}</button>`;
    }
    return html`<span class="research-tag">${props.value}</span>`;
  }

  function SectionTag(props) {
    return html`<button type="button" class="research-tag research-tag-section" data-filter-tag=${props.value}
      aria-pressed="false" title=${uiLabel("research_filter_tag")}>${props.value}</button>`;
  }

  function DossierSections(props) {
    var sections = props.sections || [];
    if (!sections.length) return null;
    var limit = 2;
    var visible = sections.slice(0, limit);
    var remaining = sections.slice(limit);
    return html`<div class="research-dossier-sections">
      <span class="ctl-note text-note">${uiLabel("research_sections")}:</span>
      ${visible.map(function (section) {
        return html`<${SectionTag} key=${section} value=${section} />`;
      })}
      ${remaining.length ? html`<details class="research-sections-disclosure">
        <summary class="research-tag research-tag-more" title=${uiLabel("research_sections")}>
          +${remaining.length} ${uiLabel("research_sections_more")}
        </summary>
        <div class="research-dossier-sections-expanded">
          ${remaining.map(function (section) {
            return html`<${SectionTag} key=${section} value=${section} />`;
          })}
        </div>
      </details>` : null}
    </div>`;
  }

  function Card(props) {
    var item = props.item;
    var filterAttr = item.filterText ? {"data-filter-text": item.filterText} : {};
    var excerpt = item.excerpt && excerptText(item.excerpt, item.title);
    return html`<div class=${item.compact ? "research-card research-card-compact" : "research-card"} ...${filterAttr}>
      <div class="research-card-header">
        <span class="research-card-title">${item.title}</span>
        ${(item.badges || []).map(function (badge, index) {
          var extra = badge.title ? {title: badge.title} : {};
          return html`<span key=${"b" + index} class=${"research-badge " + badge.cls} ...${extra}>${badge.label}</span>`;
        })}
        ${(item.metaRight && item.metaRight.length) ? html`<div class="research-card-meta">
          ${item.metaRight.map(function (meta, index) {
            var text = (typeof meta === "object" && meta !== null) ? meta.text : meta;
            var title = (typeof meta === "object" && meta !== null) ? meta.title : null;
            var attrs = title ? {title: title, "data-help": title} : {};
            return html`<span key=${"m" + index} class="ctl-note research-card-meta-pill" ...${attrs}>${text}</span>`;
          })}
        </div>` : null}
      </div>
      ${item.zotero ? html`<${CatalogueLink} library=${item.zotero.library} itemKey=${item.zotero.key} />` : null}
      ${excerpt ? html`<p class="ctl-note research-excerpt">${excerpt}</p>` : null}
      ${item.statementHtml
        ? html`<div class="research-claim-statement research-prose markdown-body my-2"
            dangerouslySetInnerHTML=${{__html: item.statementHtml}} />` : null}
      ${item.rationaleHtml
        ? html`<div class="research-decision-rationale research-prose markdown-body my-2"
            dangerouslySetInnerHTML=${{__html: item.rationaleHtml}} />` : null}
      ${item.impactHtml
        ? html`<div class="ctl-note my-1 text-small"><strong>${item.impactLabel}</strong>
            <span class="research-prose markdown-body" dangerouslySetInnerHTML=${{__html: item.impactHtml}} /></div>` : null}
      ${item.scopeText ? html`<div class="ctl-note research-claim-scope">${item.scopeText}</div>` : null}
      ${item.relatedLine ? html`<div class="ctl-note">${item.relatedLine}</div>` : null}
      ${item.dossierLine ? html`<div class="ctl-note">${item.dossierLine}</div>` : null}
      ${item.sections && item.sections.length ? html`<${DossierSections} sections=${item.sections} />` : null}
      ${item.tags && item.tags.length ? html`<div class="research-tags">
        ${item.tags.map(function (tag) {
          return html`<${Tag} key=${tag} value=${tag} interactive=${Boolean(item.tagsInteractive)} />`;
        })}
      </div>` : null}
      ${item.details ? html`<details class="research-details">
        <summary data-research-detail=${item.details} data-record-id=${item.id}>${uiLabel("research_view_details")}</summary>
        <div class="research-details-body"></div>
      </details>` : null}
      ${item.decisionImpact ? html`<button type="button" class="ctl" data-research-review-decision=${item.id}>${uiLabel("research_tools_review")}</button>` : null}
      ${item.decisionImpact ? html`<details class="research-details">
        <summary data-decision-impact=${item.id}>${uiLabel("research_decision_affected")}</summary>
        <div class="research-details-body"></div>
      </details>` : null}
      ${item.evidence ? (item.evidenceHtml
        ? html`<div class="claim-evidence-subpanel research-subpanel" id=${"claim-evidence-" + item.id}>
            <details class="research-details" open>
              <summary>${uiLabel("research_citations")}</summary>
              <div dangerouslySetInnerHTML=${{__html: item.evidenceHtml}}></div>
            </details>
          </div>`
        : html`<div class="claim-evidence-subpanel research-subpanel" id=${"claim-evidence-" + item.id}>
            <button type="button" class="ctl ctl-compact" data-load-evidence=${item.id}>${uiLabel("research_load_evidence")}</button>
          </div>`) : null}
      ${(item.reader || item.revision) ? html`<div class="research-card-actions">
        ${item.reader ? html`<button type="button" class="ctl ctl-compact" data-workspace-dossier=${item.id}>${uiLabel("reader_toggle")}</button>` : null}
        ${item.revision ? html`<div class="research-record-actions">
          <button type="button" class="ctl ctl-compact" data-research-history=${item.revision} data-record-id=${item.id}>${uiLabel("research_revision_view")}</button>
          ${!window.LixitySite.readOnly ? html`<button type="button" class="ctl ctl-compact" data-research-revise=${item.revision} data-record-id=${item.id}>${uiLabel("research_revision_edit")}</button>` : null}
        </div>` : null}
      </div>` : null}
    </div>`;
  }

  function ResearchList(props) {
    if (props.message) return html`<p class="ctl-note">${props.message}</p>`;
    if (props.loading) {
      return html`<div class="loading-state"><span class="loading-spinner" aria-hidden="true"></span>
        <span class="loading-text">${uiLabel("research_loading")}</span></div>`;
    }
    return html`<div class="research-record-list">${props.items.map(function (item) {
      return html`<${Card} key=${item.key || item.id} item=${item} />`;
    })}</div>`;
  }

  window.LixityResearchCards = {
    render: function (host, model) {
      LixityComponents.mount(host, html`<${ResearchList} ...${model} />`);
    },
  };
})();

// Research workspace: shared API access, form plumbing and escaping.
// Split of the former research.js; _JS_FILES concatenates the parts in
// the original order, so load-time behaviour is unchanged.
// Research workspace: sources, dossiers, claims, decisions, timeline and
// editorial review (extracted from dashboard.js).
function researchRecordLabel(record, kind) {
  return window.LixityComponents.recordLabel(record, uiLabel("research_name_unavailable_" + kind));
}

function researchDossierDisplayTags(tags) {
  return (Array.isArray(tags) ? tags : []).filter(function(tag) {
    return !/^manuscript-draft:[a-f0-9]{32}$/.test(tag);
  });
}

function researchPassageLabel(passage) {
  var title = researchRecordLabel({title: passage && passage.source_title}, "source");
  var quote = passage && passage.verbatim;
  return title + (typeof quote === "string" && quote.trim() ? " · “" + quote.trim().slice(0, 100) + (quote.trim().length > 100 ? "…" : "") + "”" : "");
}

// Names are presentation only. Identity, exact pins and context checks stay with
// the accepted API records; unavailable metadata never becomes a guessed name.
function researchReferenceChoices(kind, envelope) {
  var choices = [];
  if (kind === "claim") choices = Object.values(researchClaimChoices || {});
  if (kind === "dossier" && researchDossiersPayload && researchDossiersContext &&
      acceptResearchContext(researchDossiersContext, researchDossiersPayload)) {
    choices = researchDossiersPayload.dossiers || [];
  }
  if (kind === "passage") {
    choices = Object.entries(researchPassageContexts || {}).map(function(pair) {
      return Object.assign({}, pair[1], {id: pair[0]});
    });
    choices = choices.concat(((envelope && envelope.citations) || []).map(function(citation) {
      return Object.assign({}, citation, {id: citation.passage_id || citation.id});
    }));
  }
  if (kind === "claim" && envelope) {
    choices = choices.concat([envelope.from_claim, envelope.to_claim].filter(Boolean).map(function(claim) {
      return Object.assign({}, claim, {id: claim.claim_id});
    }));
  }
  return choices.filter(function(record) { return record && record.id; });
}

function researchReferenceLabel(kind, ref, envelope) {
  var candidates = researchReferenceChoices(kind, envelope).filter(function(record) { return record.id === ref.id; });
  var record = candidates.find(function(candidate) { return !ref.revision || candidate.revision === ref.revision; });
  return (kind === "passage" && record ? researchPassageLabel(record) : researchRecordLabel(record, kind)) +
    (ref.revision ? " · " + uiFormat("research_revision_number", {revision: ref.revision}) : "");
}

function disambiguateResearchOptions(field) {
  var counts = Object.create(null);
  Array.from(field.options).forEach(function(option) { counts[option.text] = (counts[option.text] || 0) + 1; });
  var positions = Object.create(null);
  Array.from(field.options).forEach(function(option) {
    var text = option.text;
    if (counts[text] > 1) {
      positions[text] = (positions[text] || 0) + 1;
      option.text += " · " + uiFormat("research_choice_number", {number:positions[text]});
    }
  });
}

function researchStatus(message, ok) {
  var text = ok === "loading" ? (message || uiLabel("research_loading")) : message;
  window.LixityComponents.setStatus("research-status-bar", text, ok, {prefix: true});
}

var researchStatusReads = new Map(), researchStatusReadContext = null;

function invalidateResearchStatusReads() {
  researchStatusReads.clear();
}

async function researchApiPost(action, payload) {
  payload = researchBoundPayload(payload);
  // Neither a pre-write read nor one started during the write can supply its refresh.
  invalidateResearchStatusReads();
  var data;
  try {
    data = await window.LixityComponents.postJson(API + "/" + action, payload || {});
  } finally {
    invalidateResearchStatusReads();
  }
  if (data.ok && ["research-ingest", "research-dossier", "research-claim-add", "research-decision-add"].includes(action) &&
      !(action === "research-dossier" && payload.action === "withdraw" && payload.dry_run)) {
    await refreshResearchProjectInfo();
  }
  return data;
}

function researchApiGet(endpoint, responseType, sharePending) {
  var isStatus = endpoint.split("?")[0] === "research/status";
  if (endpoint === "research/status") endpoint += "?view=summary";
  var token = researchContextToken();
  if (token) endpoint += (endpoint.includes("?") ? "&" : "?") + "research_token=" + encodeURIComponent(token);
  var url = API + "/" + endpoint;
  if (!isStatus) return jsonApi(url, undefined, responseType);
  // The research token identifies the exact root, including restored copies.
  var host = document.getElementById("manuscript-pdf-form") || document.getElementById("workspace-reader") || document.body;
  var project = host === document.body ? host.dataset.manuscriptProjectToken : host.dataset.projectToken;
  var context = JSON.stringify([token, project || "", document.body.dataset.manuscriptSourceSha256 || ""]);
  if (context !== researchStatusReadContext) {
    invalidateResearchStatusReads();
    researchStatusReadContext = context;
  }
  var key = JSON.stringify([context, url, responseType || null]);
  if (sharePending && researchStatusReads.has(key)) return researchStatusReads.get(key);
  // Ordinary reads replace the pending owner; automatic consumers may join only
  // while this exact observation is unfinished. No result survives settlement.
  var pending = jsonApi(url, undefined, responseType).finally(function() {
    if (researchStatusReads.get(key) === pending) researchStatusReads.delete(key);
  });
  researchStatusReads.set(key, pending);
  return pending;
}

function researchFormStatus(button, message, state) {
  var identifier = button.id + "-status";
  var status = document.getElementById(identifier);
  if (!status) {
    status = window.LixityComponents.el("p", {
      id: identifier,
      attrs: { role: "status", "aria-live": "polite" }
    });
    (button.closest(".row") || button).after(status);
  }
  window.LixityComponents.setStatus(status, message, state, { baseClass: "ctl-status research-form-status" });
}

function snapshotFieldValue(field) {
  if (!field) return "";
  if (field.multiple) return Array.from(field.selectedOptions, function(option) { return option.value; });
  return field.type === "checkbox" || field.type === "radio" ? field.checked : field.value;
}

function fieldSnapshot(identifiers) {
  return Object.fromEntries(identifiers.map(function(identifier) {
    return [identifier, snapshotFieldValue(document.getElementById(identifier))];
  }));
}

function clearResearchFields(identifiers) {
  identifiers.forEach(function(identifier) {
    var field = document.getElementById(identifier);
    if (!field) return;
    if (field._geographyEditor) field._geographyEditor.reset();
    else if (field.type === "checkbox") field.checked = false;
    else field.value = "";
  });
}

async function submitResearchForm(button, action, payload, fields, clearFields, complete, refresh) {
  if (button.disabled) return;
  var submitted = fieldSnapshot(fields), context = researchReadContext();
  var setButtonPending = window.LixityComponents.setButtonPending;
  setButtonPending(button, true);
  researchFormStatus(button, uiLabel("form_saving"), "loading");
  try {
    var result = await researchApiPost(action, payload);
    if (!button.isConnected || !acceptResearchContext(context, result)) return;
    researchFormStatus(button, result.ok ? uiLabel(complete) : result.message || uiLabel("research_status_unavailable"), result.ok ? "ok" : "err");
    if (result.ok) {
      if (JSON.stringify(fieldSnapshot(fields)) === JSON.stringify(submitted)) {
        clearResearchFields(clearFields);
      }
      refresh();
    }
    return result;
  } finally {
    setButtonPending(button, false);
  }
}

function researchContextToken() {
  var panel = document.getElementById("research-manager");
  return panel ? panel.dataset.researchToken || "" : "";
}

function researchBoundPayload(payload) {
  var token = researchContextToken();
  return token ? Object.assign({research_token: token}, payload || {}) : payload || {};
}


// Research workspace: markdown, mermaid and dossier rendering.
// Split of the former research.js; _JS_FILES concatenates the parts in
// the original order, so load-time behaviour is unchanged.
function renderMermaidSvg(escapedCode) {
  return '<figure class="research-diagram-wrap" data-research-diagram>' +
    '<p class="ctl-status loading research-diagram-loading" role="status">' + escapeHtml(uiLabel("research_details_loading")) + '</p>' +
    '<div class="research-diagram-canvas" aria-busy="true" tabindex="0" role="region" aria-label="' + escapeHtml(uiLabel("diagram_viewport")) + '"></div>' +
    '<p class="ctl-note research-diagram-note" hidden>' + escapeHtml(uiLabel("diagram_viewport")) + '</p>' +
    '<button type="button" class="ctl" data-diagram-enlarge hidden>' + escapeHtml(uiLabel("diagram_enlarge")) + '</button>' +
    '<details class="research-diagram-source"><summary>' + escapeHtml(uiLabel("research_diagram_source")) +
    '</summary><pre class="language-mermaid"><code>' + escapedCode.trim() + '</code></pre></details></figure>';
}

// Mermaid owns syntax and layout. Render only visible diagrams, retaining their
// inert source on failure; never execute diagram click bindings or load images.
(function () {
  var sequence = 0;
  var nonce = document.currentScript && document.currentScript.nonce;
  var libraryPromise = null;
  async function loadRenderer() {
    if (window.mermaid) return window.mermaid;
    var bundled = document.getElementById("research-diagram-library");
    if (!bundled) throw new Error("Diagram library unavailable");
    var script = document.createElement("script");
    if (nonce) script.nonce = nonce;
    try {
      if (bundled.dataset.src) {
        script.src = bundled.dataset.src;
        await new Promise(function(resolve, reject) {
          script.onload = resolve;
          script.onerror = function() { reject(new Error("Diagram library unavailable")); };
          document.head.appendChild(script);
        });
      } else {
        script.textContent = JSON.parse(bundled.textContent);
        document.head.appendChild(script);
      }
    } finally { script.remove(); }
    var library = window.mermaid;
    if (!library) throw new Error("Diagram library unavailable");
    library.initialize({
      startOnLoad: false, securityLevel: "strict", suppressErrorRendering: true,
      theme: "base", themeVariables: {primaryColor: "#eef4f8", primaryBorderColor: "#35516b",
        primaryTextColor: "#1f2d3a", lineColor: "#53697b", secondaryColor: "#f8fafc",
        tertiaryColor: "#f1f5f9", clusterBkg: "#f4f7fa", clusterBorder: "#bac9d6"},
      maxTextSize: 50000, maxEdges: 500, htmlLabels: false,
      flowchart: {useMaxWidth: true},
      secure: ["secure", "securityLevel", "startOnLoad", "maxTextSize", "maxEdges", "suppressErrorRendering", "htmlLabels", "flowchart", "theme", "themeVariables"],
    });
    bundled.remove();
    return library;
  }
  function renderer() {
    if (!libraryPromise) libraryPromise = loadRenderer().catch(function(error) {
      libraryPromise = null;
      throw error;
    });
    return libraryPromise;
  }
  async function render(host) {
    if (host.dataset.diagramState || !host.isConnected) return;
    host.dataset.diagramState = "pending";
    host.querySelector(".research-diagram-loading").hidden = false;
    var canvas = host.querySelector(".research-diagram-canvas");
    var code = host.querySelector("code").textContent;
    var header = code.split("\n").find(function(line) { return line.trim() && !/^\s*%%/.test(line); }) || "";
    var restricted = false;
    try {
      // Rendering itself creates temporary DOM. Reject resource-bearing and
      // configurable syntax before calling Mermaid, not only after its output.
      restricted = !/^(?:graph|flowchart|sequenceDiagram|classDiagram|stateDiagram(?:-v2)?|erDiagram|gantt|journey|pie|timeline|gitGraph|quadrantChart|requirementDiagram|xychart(?:-beta)?)\b/i.test(header.trim()) ||
        /%%\s*\{|@\s*\{|!\[|<(?:img|image|svg|iframe|foreignObject|script|style)\b/i.test(code) ||
        /(?:^|[;\r\n])\s*(?:classDef|style|linkStyle|click|links?)\b/i.test(code);
      if (restricted) throw new Error("Disabled diagram features");
      if (code.length > 50000) throw new Error("Diagram size limit");
      var library = await renderer();
      var result = await library.render("lixity-diagram-" + (++sequence), code);
      if (!host.isConnected) { delete host.dataset.diagramState; return; }
      var parsed = new DOMParser().parseFromString(result.svg, "image/svg+xml");
      var svg = parsed.documentElement;
      if (svg.localName !== "svg") throw new Error("Invalid diagram output");
      svg.querySelectorAll("script, foreignObject, image").forEach(function(node) { node.remove(); });
      svg.querySelectorAll("*").forEach(function(node) {
        Array.from(node.attributes).forEach(function(attribute) {
          if (/^on/i.test(attribute.name) || (/href$/i.test(attribute.name) && !attribute.value.startsWith("#")))
            node.removeAttribute(attribute.name);
        });
      });
      svg.classList.add("research-diagram");
      // Preserve Mermaid's layout and label size; the canvas scrolls when the
      // intrinsic diagram is wider than the dossier, instead of shrinking it.
      var box = svg.viewBox.baseVal;
      if (box.width > 0 && box.height > 0) {
        svg.setAttribute("width", box.width);
        svg.setAttribute("height", box.height);
      }
      svg.setAttribute("role", "img");
      if (!svg.hasAttribute("aria-label") && !svg.hasAttribute("aria-labelledby")) svg.setAttribute("aria-label", uiLabel("research_diagram_source"));
      svg.querySelectorAll(".node").forEach(function(node) { node.classList.add("rd-node"); });
      canvas.replaceChildren(document.importNode(svg, true));
      host.querySelector(".research-diagram-note").hidden = false;
      host.querySelector("[data-diagram-enlarge]").hidden = false;
      host.dataset.diagramState = "ready";
    } catch (_) {
      canvas.textContent = uiLabel(restricted ? "diagram_restricted" : "diagram_failed");
      host.querySelector("details").open = true;
      host.dataset.diagramState = "failed";
    } finally {
      canvas.setAttribute("aria-busy", "false");
      host.querySelector(".research-diagram-loading").hidden = true;
    }
  }
  var visible = "IntersectionObserver" in window ? new IntersectionObserver(function(entries) {
    entries.forEach(function(entry) { if (entry.isIntersecting) { visible.unobserve(entry.target); render(entry.target); } });
  }, {rootMargin: "150px"}) : null;
  function observe(root, removed) {
    if (!(root instanceof Element)) return;
    var hosts = root.matches("[data-research-diagram]") ? [root] : root.querySelectorAll("[data-research-diagram]");
    hosts.forEach(function(host) {
      if (removed) { if (visible) visible.unobserve(host); }
      else if (!host.dataset.diagramState) { if (visible) visible.observe(host); else render(host); }
    });
  }
  new MutationObserver(function(records) { records.forEach(function(record) {
    record.removedNodes.forEach(function(node) { observe(node, true); });
    record.addedNodes.forEach(function(node) { observe(node, false); });
  }); })
    .observe(document.body, {childList: true, subtree: true});
  observe(document.body);
  document.addEventListener("click", function(event) {
    var button = event.target.closest("[data-diagram-enlarge]");
    if (!button || !window.LixityResearchMedia) return;
    var host = button.closest("[data-research-diagram]"), svg = host.querySelector("svg");
    if (!svg) return;
    var clone = svg.cloneNode(true), box = svg.viewBox.baseVal;
    clone.setAttribute("width", Math.max(1, box.width));
    clone.setAttribute("height", Math.max(1, box.height));
    var url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(clone)], {type: "image/svg+xml"}));
    var opened = window.LixityResearchMedia.open([{src: url, width: Math.max(1, box.width), height: Math.max(1, box.height),
      alt: svg.getAttribute("aria-label") || uiLabel("diagram_enlarge"), caption: uiLabel("research_diagram_source")}], 0, button,
      function() { URL.revokeObjectURL(url); });
    if (!opened) URL.revokeObjectURL(url);
  });
})();

function formatMathFormula(latex, isDisplay, isInner) {
  if (!latex) return "";
  var raw = latex.replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'");
  // Only formatter-generated tags may become HTML.
  var math = raw.replace(/</g, "&lt;").replace(/>/g, "&gt;");

  var tagTokens = [], tagPrefix = "@@@LIXITYMATHTOKEN";
  function stash(html) {
    var tok = tagPrefix + tagTokens.length + "END@@@";
    tagTokens.push(html);
    return tok;
  }

  // Helper: extract balanced braces { ... } starting at index
  function extractBalanced(str, startIdx, openCh, closeCh) {
    if (str[startIdx] !== openCh) return null;
    var depth = 1;
    for (var i = startIdx + 1; i < str.length; i++) {
      if (str[i] === openCh) depth++;
      else if (str[i] === closeCh) {
        depth--;
        if (depth === 0) return { content: str.slice(startIdx + 1, i), endIndex: i };
      }
    }
    return null;
  }

  // Environments: matrix, pmatrix, bmatrix, vmatrix, cases, aligned
  math = math.replace(/\\begin\{(matrix|pmatrix|bmatrix|vmatrix|aligned|cases)\}([\s\S]*?)\\end\{\1\}/g, function(_, env, body) {
    var rows = body.trim().split(/\\\\|\n/).map(function(r) { return r.trim(); }).filter(Boolean);
    var openBrack = env === "pmatrix" ? "(" : env === "bmatrix" ? "[" : env === "vmatrix" ? "|" : env === "cases" ? "{" : "";
    var closeBrack = env === "pmatrix" ? ")" : env === "bmatrix" ? "]" : env === "vmatrix" ? "|" : env === "cases" ? "" : "";
    var tableRows = rows.map(function(row) {
      var cells = row.split(/&(?!lt;|gt;)/).map(function(c) {
        return '<td class="math-cell">' + formatMathFormula(c.trim(), false, true) + '</td>';
      }).join("");
      return '<tr>' + cells + '</tr>';
    }).join("");
    var matrixHtml = '<span class="math-matrix-wrap' + (openBrack ? ' math-delimited' : '') + '">' +
      (openBrack ? '<span class="math-delim">' + openBrack + '</span>' : '') +
      '<table class="math-matrix"><tbody>' + tableRows + '</tbody></table>' +
      (closeBrack ? '<span class="math-delim">' + closeBrack + '</span>' : '') +
      '</span>';
    return stash(matrixHtml);
  });

  // Balanced fractions: \frac{...}{...} and \dfrac{...}{...}
  for (var fIter = 0; fIter < 8; fIter++) {
    var fMatch = /\\(?:d)?frac(?=\{)/.exec(math);
    if (!fMatch) break;
    var nStart = fMatch.index + fMatch[0].length;
    var num = extractBalanced(math, nStart, "{", "}");
    if (!num) break;
    var dStart = num.endIndex + 1;
    while (dStart < math.length && /\s/.test(math[dStart])) dStart++;
    var den = extractBalanced(math, dStart, "{", "}");
    if (!den) break;
    var numHtml = formatMathFormula(num.content, false, true);
    var denHtml = formatMathFormula(den.content, false, true);
    var fracHtml = '<span class="math-frac"><span class="math-num">' + numHtml + '</span><span class="math-denom">' + denHtml + '</span></span>';
    math = math.slice(0, fMatch.index) + stash(fracHtml) + math.slice(den.endIndex + 1);
  }

  // Roots: \sqrt[n]{x} or \sqrt{x}
  for (var rIter = 0; rIter < 6; rIter++) {
    var rMatch = /\\sqrt(?:\[([^\]]+)\])?(?=\{)/.exec(math);
    if (!rMatch) break;
    var rStart = rMatch.index + rMatch[0].length;
    var rad = extractBalanced(math, rStart, "{", "}");
    if (!rad) break;
    var radHtml = formatMathFormula(rad.content, false, true);
    var rootHtml = rMatch[1] ? '<sup class="math-root">' + formatMathFormula(rMatch[1], false, true) + '</sup>' : '';
    var sqrtHtml = '<span class="math-sqrt">' + rootHtml + '<span class="math-surd">√</span><span class="math-radicand">' + radHtml + '</span></span>';
    math = math.slice(0, rMatch.index) + stash(sqrtHtml) + math.slice(rad.endIndex + 1);
  }

  // Styles & fonts
  math = math.replace(/\\(?:text|mathrm|operatorname)\{([^{}]+)\}/g, function(_, text) {
    return stash('<span class="math-text">' + text + '</span>');
  });
  math = math.replace(/\\mathbf\{([^{}]+)\}/g, function(_, text) {
    return stash('<strong>' + text + '</strong>');
  });
  math = math.replace(/\\mathit\{([^{}]+)\}/g, function(_, text) {
    return stash('<em>' + text + '</em>');
  });
  math = math.replace(/\\mathbb\{([^{}]+)\}/g, function(_, char) {
    var bbMap = {R:"ℝ", N:"ℕ", Z:"ℤ", Q:"ℚ", C:"ℂ", P:"ℙ", E:"𝔼", H:"ℍ"};
    return bbMap[char] || char;
  });
  math = math.replace(/\\mathcal\{([^{}]+)\}/g, function(_, char) {
    return stash('<span class="math-cal" style="font-family:serif;font-style:italic;">' + char + '</span>');
  });
  math = math.replace(/\\underline\{([^{}]+)\}/g, function(_, text) {
    return stash('<u>' + text + '</u>');
  });

  // Greek alphabet
  var greekMap = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varepsilon": "ε",
    "zeta": "ζ", "eta": "η", "theta": "θ", "vartheta": "ϑ", "iota": "ι", "kappa": "κ",
    "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π", "varpi": "ϖ",
    "rho": "ρ", "varrho": "ϱ", "sigma": "σ", "varsigma": "ς", "tau": "τ", "upsilon": "υ",
    "phi": "φ", "varphi": "ϕ", "chi": "χ", "psi": "ψ", "omega": "ω",
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Xi": "Ξ", "Pi": "Π",
    "Sigma": "Σ", "Upsilon": "Υ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω"
  };
  math = math.replace(/\\(alpha|beta|gamma|delta|epsilon|varepsilon|zeta|eta|theta|vartheta|iota|kappa|lambda|mu|nu|xi|pi|varpi|rho|varrho|sigma|varsigma|tau|upsilon|phi|varphi|chi|psi|omega|Gamma|Delta|Theta|Lambda|Xi|Pi|Sigma|Upsilon|Phi|Psi|Omega)\b/g, function(_, g) {
    return greekMap[g] || g;
  });

  // Operators & symbols
  var opMap = {
    "sum": "∑", "prod": "∏", "coprod": "∐", "int": "∫", "oint": "∮", "iint": "∬", "iiint": "∭",
    "times": "×", "cdot": "·", "pm": "±", "mp": "∓", "div": "÷", "ast": "∗", "star": "★",
    "approx": "≈", "sim": "∼", "simeq": "≃", "cong": "≅", "equiv": "≡", "ne": "≠", "neq": "≠",
    "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "ll": "≪", "gg": "≫",
    "in": "∈", "notin": "∉", "ni": "∋", "subset": "⊂", "supset": "⊃", "subseteq": "⊆", "supseteq": "⊇",
    "cap": "∩", "cup": "∪", "setminus": "∖", "emptyset": "∅",
    "to": "→", "rightarrow": "→", "leftarrow": "←", "leftrightarrow": "↔",
    "Rightarrow": "⇒", "Leftarrow": "⇐", "Leftrightarrow": "⇔", "mapsto": "↦",
    "partial": "∂", "nabla": "∇", "infty": "∞", "forall": "∀", "exists": "∃", "nexists": "∄", "neg": "¬",
    "dots": "…", "ldots": "…", "cdots": "⋯", "vdots": "⋮", "ddots": "⋱"
  };
  math = math.replace(/\\(sum|prod|coprod|int|oint|iint|iiint|times|cdot|pm|mp|div|ast|star|approx|sim|simeq|cong|equiv|ne|neq|le|leq|ge|geq|ll|gg|in|notin|ni|subset|supset|subseteq|supseteq|cap|cup|setminus|emptyset|to|rightarrow|leftarrow|leftrightarrow|Rightarrow|Leftarrow|Leftrightarrow|mapsto|partial|nabla|infty|forall|exists|nexists|neg|dots|ldots|cdots|vdots|ddots)\b/g, function(_, op) {
    return opMap[op] || op;
  });

  // Standard math functions
  math = math.replace(/\\(sin|cos|tan|arcsin|arccos|arctan|sinh|cosh|tanh|ln|log|exp|min|max|lim|sup|inf|det|gcd|deg|dim|ker|hom|arg|Pr)\b/g, function(_, fn) {
    return stash('<span class="math-func">' + fn + '</span>');
  });

  // Spacing & delimiters
  math = math.replace(/\\quad/g, " &emsp; ");
  math = math.replace(/\\qquad/g, " &emsp;&emsp; ");
  math = math.replace(/\\[,;:!]/g, " ");
  math = math.replace(/\\([#$%&_{}])/g, "$1");
  math = math.replace(/\\left\(/g, "(").replace(/\\right\)/g, ")");
  math = math.replace(/\\left\[/g, "[").replace(/\\right\]/g, "]");
  math = math.replace(/\\left\\\{/g, "{").replace(/\\right\\\}/g, "}");
  math = math.replace(/\\left\|/g, "|").replace(/\\right\|/g, "|");
  math = math.replace(/\\langle/g, "⟨").replace(/\\rangle/g, "⟩");
  math = math.replace(/\\lceil/g, "⌈").replace(/\\rceil/g, "⌉");
  math = math.replace(/\\lfloor/g, "⌊").replace(/\\rfloor/g, "⌋");

  // Balanced exponents and subscripts: ^{...} and _{...}
  for (var sIter = 0; sIter < 10; sIter++) {
    var subMatch = /_\{/.exec(math);
    var supMatch = /\^\{/.exec(math);
    if (!subMatch && !supMatch) break;
    if (subMatch && (!supMatch || subMatch.index < supMatch.index)) {
      var sObj = extractBalanced(math, subMatch.index + 1, "{", "}");
      if (sObj) {
        math = math.slice(0, subMatch.index) + stash('<sub>' + formatMathFormula(sObj.content, false, true) + '</sub>') + math.slice(sObj.endIndex + 1);
        continue;
      }
    }
    if (supMatch) {
      var pObj = extractBalanced(math, supMatch.index + 1, "{", "}");
      if (pObj) {
        math = math.slice(0, supMatch.index) + stash('<sup>' + formatMathFormula(pObj.content, false, true) + '</sup>') + math.slice(pObj.endIndex + 1);
        continue;
      }
    }
    break;
  }
  // Single char exponents and subscripts
  math = math.replace(/\^([0-9a-zA-Zα-ωΑ-Ω+-])/g, "<sup>$1</sup>");
  math = math.replace(/_([0-9a-zA-Zα-ωΑ-Ω+-])/g, "<sub>$1</sub>");

  // Single variable italicization
  math = math.replace(/<[^>]+>/g, stash);
  math = math.replace(/</g, "&lt;").replace(/>/g, "&gt;");
  math = math.replace(/\b([a-zA-Z])\b/g, "<i>$1</i>");

  // Restore stashed tokens in reverse (and loop if tokens were nested)
  for (var pass = 0; pass < 3; pass++) {
    for (var t = tagTokens.length - 1; t >= 0; t--) {
      var tok = tagPrefix + t + "END@@@";
      if (math.includes(tok)) {
        math = math.split(tok).join(tagTokens[t]);
      }
    }
  }

  if (isInner) return math;

  var cls = isDisplay ? "math-display" : "math-inline";
  var tag = isDisplay ? "div" : "span";
  return '<' + tag + ' class="' + cls + '" role="math" aria-label="' + escapeHtml(latex).replace(/"/g, '&quot;') + '">' + math + '</' + tag + '>';
}

function renderAlertBox(type, content, inlineParser, folded, titleOverride) {
  var alertType = type.toUpperCase();
  var typeLower = alertType.toLowerCase();
  var lang = (window.LixitySite && window.LixitySite.language) || (document.documentElement.lang || "en").split("-")[0] || "en";
  var titleKey = "alert_title_" + typeLower;
  var localizedTitle = typeof uiLabel === "function" ? uiLabel(titleKey) : titleKey;
  var defaultTitle = localizedTitle && localizedTitle !== titleKey ? localizedTitle : alertType;
  void lang;

  var iconKey = {
    NOTE: "info", INFO: "info", TIP: "lightbulb", IMPORTANT: "alert-circle",
    WARNING: "triangle-alert", CAUTION: "shield-alert", SUCCESS: "check-circle",
    QUESTION: "help-circle", FAQ: "help-circle", QUOTE: "quote", BUG: "bug", EXAMPLE: "list"
  }[alertType] || "info";

  var icon = "";
  if (window.LixityIcons && window.LixityIcons.has(iconKey)) {
    icon = window.LixityIcons.svg(iconKey, { className: "markdown-alert-icon", size: 16 });
  } else {
    var defaultIcons = {
      NOTE: '<svg class="markdown-alert-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M0 8a8 8 0 1 1 16 0A8 8 0 0 1 0 8Zm8-6.5a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13ZM6.5 7.75A.75.75 0 0 1 7.25 7h1a.75.75 0 0 1 .75.75v2.75h.25a.75.75 0 0 1 0 1.5h-2a.75.75 0 0 1 0-1.5h.25v-2h-.25a.75.75 0 0 1-.75-.75ZM8 6a1 1 0 1 1 0-2 1 1 0 0 1 0 2Z"/></svg>',
      TIP: '<svg class="markdown-alert-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M8 1.5c-2.36 0-4.25 1.9-4.25 4.25 0 1.45.71 2.73 1.8 3.52.4.29.65.74.65 1.23v.5a.75.75 0 0 0 .75.75h2.1a.75.75 0 0 0 .75-.75v-.5c0-.49.25-.94.65-1.23 1.09-.79 1.8-2.07 1.8-3.52 0-2.35-1.89-4.25-4.25-4.25Zm-1.25 12a.75.75 0 0 1 .75-.75h1a.75.75 0 0 1 0 1.5h-1a.75.75 0 0 1-.75-.75Zm.25 1.75a.5.5 0 0 1 .5-.5h.98a.5.5 0 0 1 0 1H7.5a.5.5 0 0 1-.5-.5Z"/></svg>',
      IMPORTANT: '<svg class="markdown-alert-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M0 8a8 8 0 1 1 16 0A8 8 0 0 1 0 8Zm8-6.5a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13ZM8 3.75a.75.75 0 0 0-.75.75v4a.75.75 0 0 0 1.5 0v-4A.75.75 0 0 0 8 3.75Zm0 7.5a1 1 0 1 0 0 2 1 1 0 0 0 0-2Z"/></svg>',
      WARNING: '<svg class="markdown-alert-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M6.457 1.047c.659-1.234 2.427-1.234 3.086 0l6.082 11.378A1.75 1.75 0 0 1 14.082 15H1.918a1.75 1.75 0 0 1-1.543-2.575Zm1.763.707a.25.25 0 0 0-.44 0L1.698 13.132a.25.25 0 0 0 .22.368h12.164a.25.25 0 0 0 .22-.368Zm.53 3.996v2.5a.75.75 0 0 1-1.5 0v-2.5a.75.75 0 0 1 1.5 0ZM8 10.75a1 1 0 1 1 0 2 1 1 0 0 1 0-2Z"/></svg>',
      CAUTION: '<svg class="markdown-alert-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M4.47.04c.37-.04.74.08 1.03.32L15.64 10.5a1.5 1.5 0 0 1 .42 1.48 1.5 1.5 0 0 1-1.04 1.04l-10.14 2.9a1.5 1.5 0 0 1-1.48-.42L.36 5.36A1.5 1.5 0 0 1 .28 3.9L3.44.42A1.5 1.5 0 0 1 4.47.04ZM8 4a.75.75 0 0 0-.75.75v3.5a.75.75 0 0 0 1.5 0v-3.5A.75.75 0 0 0 8 4Zm0 6.5a1 1 0 1 0 0 2 1 1 0 0 0 0-2Z"/></svg>'
    };
    icon = defaultIcons[alertType] || defaultIcons.NOTE;
  }

  var bodyLines = content.trim().split("\n");
  if (!titleOverride && bodyLines.length && /^\*\*([^*]+)\*\*:?$/.test(bodyLines[0].trim())) {
    titleOverride = bodyLines[0].trim().replace(/^\*\*|\*\*:?$/g, "").trim();
    bodyLines.shift();
  }
  var alertTitle = titleOverride || defaultTitle;
  var parse = inlineParser || function(s) { return s; };
  var bodyHtml = parse(bodyLines.join("\n").trim()).replace(/\n/g, '<br>');

  var isFoldable = folded === true || folded === false;
  var tag = isFoldable ? "details" : "div";
  var titleTag = isFoldable ? "summary" : "p";
  var openAttr = folded === false ? " open" : "";

  return '<' + tag + ' class="markdown-alert markdown-alert-' + typeLower + '"' + openAttr + ' role="region" aria-label="' + alertTitle.replace(/"/g, "&quot;") + '">' +
    '<' + titleTag + ' class="markdown-alert-title">' + icon + '<span>' + alertTitle + '</span></' + titleTag + '>' +
    '<div class="markdown-alert-content">' + (bodyHtml ? '<p>' + bodyHtml + '</p>' : '') + '</div>' +
    '</' + tag + '>';
}

function renderSafeMarkdown(rawText, dossierContext) {
  if (!rawText) return "";
  var imageRender = window.LixityDossierImages && dossierContext ? window.LixityDossierImages.prepareMarkdown(rawText, dossierContext) : null;
  var text = escapeHtml(imageRender ? imageRender.text : rawText);

  var codeBlocks = [], codeToken = "LIXITYCODEBLOCKTOKEN";
  while (text.includes(codeToken)) codeToken += "X";
  function protectCode(code, lang) {
    var placeholder = codeToken + codeBlocks.length + "END";
    var language = /^[a-zA-Z0-9_-]+$/.test(lang || "") ? lang : "";
    codeBlocks.push(language.toLowerCase() === "mermaid" ? renderMermaidSvg(code) :
      '<pre><code' + (language ? ' class="language-' + language + '"' : '') + '>' + code + '</code></pre>');
    return "\n\n" + placeholder + "\n\n";
  }
  var codeLines = text.replace(/\r\n?/g, "\n").split("\n"), protectedLines = [];
  // Match the backend's literal-block boundaries before looking for headings:
  // tilde/backtick fences of any supported length and indented code are data.
  for (var lineIndex = 0; lineIndex < codeLines.length; lineIndex++) {
    var line = codeLines[lineIndex], fence = line.match(/^ {0,3}(`{3,}|~{3,})(.*)$/);
    if (fence && (fence[1][0] !== "`" || !fence[2].includes("`"))) {
      var literal = [], language = fence[2].trim().split(/\s+/)[0];
      for (lineIndex++; lineIndex < codeLines.length; lineIndex++) {
        var close = codeLines[lineIndex].match(/^ {0,3}(`{3,}|~{3,})\s*$/);
        if (close && close[1][0] === fence[1][0] && close[1].length >= fence[1].length) break;
        literal.push(codeLines[lineIndex]);
      }
      protectedLines.push(protectCode(literal.join("\n"), language));
    } else if (/^(    |\t)/.test(line)) {
      var indented = [];
      while (lineIndex < codeLines.length && (/^(    |\t)/.test(codeLines[lineIndex]) || !codeLines[lineIndex].trim())) {
        indented.push(codeLines[lineIndex].replace(/^(    |\t)/, "")); lineIndex++;
      }
      lineIndex--;
      var firstNonEmpty = indented.find(function(l) { return l.trim(); }) || "";
      if (/^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]/i.test(firstNonEmpty.trim())) {
        protectedLines.push.apply(protectedLines, indented);
      } else {
        protectedLines.push(protectCode(indented.join("\n").replace(/\n+$/, ""), ""));
      }
    } else if (!/^&lt;!-- (?:lixity:character-analysis [a-f0-9]{64}|\/lixity:character-analysis) --&gt;$/.test(line)) {
      protectedLines.push(line);
    }
  }
  text = protectedLines.join("\n");

  // Headings are block boundaries even without surrounding blank lines. Fenced
  // code was replaced above, so literal headings there remain untouched.
  var blocks = [], pendingLines = [];
  function flushLines() { if (pendingLines.length) blocks.push(pendingLines.join("\n")); pendingLines = []; }
  text.replace(/\r\n?/g, "\n").split("\n").forEach(function(line) {
    if (/^ {0,3}#{1,6}[ \t]+\S/.test(line)) { flushLines(); blocks.push(line.trimStart()); }
    else if (!line.trim()) flushLines();
    else pendingLines.push(line);
  });
  flushLines();
  var htmlBlocks = [];

  function parseInline(str, noLinks) {
    // Keep generated tags, attributes and literal code/math out of emphasis
    // substitutions. Tokens contain no markup delimiters and cannot match data.
    var protectedHtml = [], usedPrefixes = new Set(str.match(/@@@LIXITYINLINE[0-9]+END/g) || []);
    var serial = 0;
    while (usedPrefixes.has("@@@LIXITYINLINE" + serial + "END")) serial++;
    var prefix = "@@@LIXITYINLINE" + serial + "END";
    function protect(html) {
      var token = prefix + protectedHtml.length + "@@@";
      protectedHtml.push(html);
      return token;
    }
    str = str.replace(/\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g, function(m, target, label) {
      if (noLinks) return m;
      var cleanTarget = target.trim();
      var displayLabel = (label || cleanTarget).trim();
      var slug = cleanTarget.replace(/\s+/g, "_");
      var title = (typeof uiLabel === "function" ? uiLabel("research_internal_reference_label") : "") || "Reference";
      return protect('<a class="lixity-ref lixity-wikilink" href="#dossier-' + slug.replace(/"/g, "&quot;") + '" data-dossier-link="' + cleanTarget.replace(/"/g, "&quot;") + '" title="' + title.replace(/"/g, "&quot;") + '">' + parseInline(displayLabel, true) + '</a>');
    });

    str = str.replace(/`([^`]+)`|\$\$([\s\S]+?)\$\$|\$([^$\n]+?)\$|\[([^\]]+)\]\(([^)]+)\)/g, function(m, code, displayMath, math, label, url) {
      if (code !== undefined) return protect('<code>' + code + '</code>');
      if (displayMath !== undefined) return protect(formatMathFormula(displayMath, true));
      if (math !== undefined) return protect(formatMathFormula(math, false));
      if (noLinks) return m;
      var cleanUrl = url.trim();
      if (/^lixity:/i.test(cleanUrl)) {
        var referenceTitle = uiLabel("research_internal_reference_label");
        return protect('<span class="lixity-ref" title="' + referenceTitle.replace(/"/g, "&quot;") + '">' + parseInline(label, true) + '</span>');
      }
      var visibleLabel = parseInline(label, true);
      if (window.LixitySite.readOnly && !/^(https?:\/\/|#)/i.test(cleanUrl)) {
        var resource = window.LixitySite.resourceUrl(cleanUrl);
        return protect(resource ? '<a href="' + resource.replace(/"/g, "&quot;") + '" target="_blank" rel="noopener">' + visibleLabel + '</a>' : visibleLabel + ' (' + cleanUrl + ')');
      }
      if (/^(javascript|data|vbscript):/i.test(cleanUrl)) {
        return protect(visibleLabel + ' (' + cleanUrl + ')');
      }
      if (/^(https?:\/\/|\/(?!\/)|#)/i.test(cleanUrl)) {
        return protect('<a href="' + cleanUrl.replace(/"/g, "&quot;") + '" target="_blank" rel="noopener noreferrer nofollow">' + visibleLabel + '</a>');
      }
      return protect(visibleLabel + ' (' + cleanUrl + ')');
    });

    str = str.replace(/\\textbf\{([^{}]+)\}/g, '<strong>$1</strong>');
    str = str.replace(/\\textit\{([^{}]+)\}/g, '<em>$1</em>');
    str = str.replace(/\\emph\{([^{}]+)\}/g, '<em>$1</em>');
    str = str.replace(/\\underline\{([^{}]+)\}/g, '<u>$1</u>');
    str = str.replace(/\\texttt\{([^{}]+)\}/g, '<code>$1</code>');
    str = str.replace(/\\sout\{([^{}]+)\}/g, '<del>$1</del>');
    str = str.replace(/\\textsc\{([^{}]+)\}/g, '<span style="font-variant: small-caps;">$1</span>');

    str = str.replace(/==([^=\n]+)==/g, '<mark class="markdown-highlight">$1</mark>');
    str = str.replace(/~~(.+?)~~/g, '<del>$1</del>');
    str = str.replace(/\*\*\*(.+?)\*\*\*/g, '<strong><em>$1</em></strong>');
    str = str.replace(/___(.+?)___/g, '<strong><em>$1</em></strong>');
    str = str.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
    str = str.replace(/__(.+?)__/g, '<strong>$1</strong>');
    str = str.replace(/\*([^*]+)\*/g, '<em>$1</em>');
    str = str.replace(/_([^_]+)_/g, '<em>$1</em>');
    str = str.replace(/\^([0-9a-zA-Z+-]+)\^/g, '<sup>$1</sup>');
    str = str.replace(/~([0-9a-zA-Z+-]+)~/g, '<sub>$1</sub>');

    str = str.replace(new RegExp(prefix + "([0-9]+)@@@", "g"), function(_, i) {
      return protectedHtml[Number(i)];
    });

    return str;
  }

  for (var b = 0; b < blocks.length; b++) {
    var block = blocks[b].trim();
    if (!block) continue;

    if (/^@@@CODE_BLOCK_\d+@@@$/.test(block)) {
      htmlBlocks.push(block);
      continue;
    }

    var headingMatch = block.match(/^(#{1,6})\s+(.*)$/);
    if (headingMatch && !headingMatch[2].includes("\n")) {
      var level = headingMatch[1].length;
      var headingTitle = headingMatch[2].replace(/[ \t]+#+[ \t]*$/, "").trim();
      htmlBlocks.push('<h' + level + ' data-dossier-heading="' + headingTitle.replace(/"/g, "&quot;") + '">' + parseInline(headingTitle) + '</h' + level + '>');
      continue;
    }

    if (/^(\*{3,}|-{3,}|_{3,})$/.test(block)) {
      htmlBlocks.push('<hr>');
      continue;
    }

    var lines = block.split("\n");
    var isBlockquote = lines.every(function(l) { return /^\s*&gt;/.test(l); });
    if (isBlockquote) {
      var bqContent = lines.map(function(l) { return l.replace(/^\s*&gt;\s?/, ""); }).join("\n");
      var alertMatch = bqContent.match(/^\s*\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION|INFO|SUCCESS|QUESTION|FAQ|QUOTE|BUG|EXAMPLE)\]([+-])?(?:[ \t]+([^\n]*))?\s*\n?([\s\S]*)$/i);
      if (alertMatch) {
        var folded = alertMatch[2] === "-" ? true : alertMatch[2] === "+" ? false : null;
        var customTitle = alertMatch[3] ? alertMatch[3].trim() : null;
        htmlBlocks.push(renderAlertBox(alertMatch[1], alertMatch[4], parseInline, folded, customTitle));
        continue;
      }
      htmlBlocks.push('<blockquote><p>' + parseInline(bqContent).replace(/\n/g, '<br>') + '</p></blockquote>');
      continue;
    }

    var bareAlertMatch = block.match(/^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION|INFO|SUCCESS|QUESTION|FAQ|QUOTE|BUG|EXAMPLE)\]([+-])?(?:[ \t]+([^\n]*))?\s*\n?([\s\S]*)$/i);
    if (bareAlertMatch) {
      var bFolded = bareAlertMatch[2] === "-" ? true : bareAlertMatch[2] === "+" ? false : null;
      var bTitle = bareAlertMatch[3] ? bareAlertMatch[3].trim() : null;
      htmlBlocks.push(renderAlertBox(bareAlertMatch[1], bareAlertMatch[4], parseInline, bFolded, bTitle));
      continue;
    }

    var cleanLines = lines.filter(function(l) { return l.trim(); });
    var isTsv = cleanLines.length >= 2 && cleanLines.every(function(l) { return l.includes("\t"); });
    if (isTsv) {
      var headCells = cleanLines[0].split("\t").map(function(c) { return '<th>' + parseInline(c.trim()) + '</th>'; }).join("");
      var rowHtml = cleanLines.slice(1).map(function(line) {
        var cells = line.split("\t").map(function(c) { return '<td>' + parseInline(c.trim()) + '</td>'; }).join("");
        return '<tr>' + cells + '</tr>';
      }).join("");
      htmlBlocks.push('<div class="table-wrap"><table class="research-table"><thead><tr>' + headCells + '</tr></thead><tbody>' + rowHtml + '</tbody></table></div>');
      continue;
    }

    if (lines.length >= 2 && lines[0].includes("|")) {
      var hasDelimiter = cleanLines.length >= 2 && cleanLines[1].includes("-") && cleanLines[1].includes("|");
      var isPipeTable = hasDelimiter || (cleanLines.length >= 2 && cleanLines.every(function(l) { return (l.match(/\|/g) || []).length >= 2; }));
      if (isPipeTable) {
        var dataStart = hasDelimiter ? 2 : 1;
        var alignments = [];
        if (hasDelimiter) {
          var sepCells = cleanLines[1].trim().replace(/^\||\|$/g, "").split("|");
          alignments = sepCells.map(function(c) {
            var trimmed = c.trim(), left = trimmed.startsWith(":"), right = trimmed.endsWith(":");
            return left && right ? "center" : right ? "right" : left ? "left" : "";
          });
        }

        var headerCells = cleanLines[0].trim().replace(/^\||\|$/g, "").split("|");
        var thHtml = headerCells.map(function(cell, idx) {
          var align = alignments[idx] ? ' style="text-align:' + alignments[idx] + '"' : '';
          return '<th' + align + '>' + parseInline(cell.trim()) + '</th>';
        }).join("");

        var tbRowsHtml = [];
        for (var r = dataStart; r < cleanLines.length; r++) {
          if (!cleanLines[r].trim()) continue;
          var rowCells = cleanLines[r].trim().replace(/^\||\|$/g, "").split("|");
          var tdHtml = rowCells.map(function(cell, idx) {
            var align = alignments[idx] ? ' style="text-align:' + alignments[idx] + '"' : '';
            return '<td' + align + '>' + parseInline(cell.trim()) + '</td>';
          }).join("");
          tbRowsHtml.push('<tr>' + tdHtml + '</tr>');
        }

        htmlBlocks.push('<div class="table-wrap"><table class="research-table"><thead><tr>' + thHtml + '</tr></thead><tbody>' + tbRowsHtml.join("") + '</tbody></table></div>');
        continue;
      }
    }

    var startsUnordered = /^\s*[-*+]\s+/.test(lines[0]);
    var startsOrdered = /^\s*\d+\.\s+/.test(lines[0]);
    if (startsUnordered || startsOrdered) {
      var isOrd = startsOrdered;
      var items = [], currentItem = null;
      var itemRegex = isOrd ? /^\s*\d+\.\s+(.*)$/ : /^\s*[-*+]\s+(.*)$/;
      for (var li = 0; li < lines.length; li++) {
        var lMatch = lines[li].match(itemRegex);
        if (lMatch) {
          if (currentItem !== null) items.push(currentItem);
          currentItem = lMatch[1];
        } else if (currentItem !== null) {
          currentItem += "\n" + lines[li].replace(/^\s{2,4}/, "");
        }
      }
      if (currentItem !== null) items.push(currentItem);
      if (items.length) {
        var liItemsHtml = items.map(function(itemText) {
          var isTask = false;
          var content = itemText;
          if (/^\[\s\]\s+/.test(content)) {
            content = '<input type="checkbox" disabled class="task-list-item-checkbox"> ' + parseInline(content.replace(/^\[\s\]\s+/, ""));
            isTask = true;
          } else if (/^\[[xX]\]\s+/.test(content)) {
            content = '<input type="checkbox" checked disabled class="task-list-item-checkbox"> ' + parseInline(content.replace(/^\[[xX]\]\s+/, ""));
            isTask = true;
          } else {
            content = parseInline(content).replace(/\n/g, '<br>');
          }
          return '<li' + (isTask ? ' class="task-list-item"' : '') + '>' + content + '</li>';
        }).join("");
        htmlBlocks.push(isOrd ? ('<ol>' + liItemsHtml + '</ol>') : ('<ul>' + liItemsHtml + '</ul>'));
        continue;
      }
    }

    htmlBlocks.push('<p>' + parseInline(lines.join("\n")).replace(/\n/g, '<br>') + '</p>');
  }

  var resultHtml = htmlBlocks.join("\n");
  codeBlocks.forEach(function(cbHtml, i) {
    var token = codeToken + i + "END";
    resultHtml = resultHtml.replace("<p>" + token + "</p>", function() {return cbHtml;})
      .replace(token, function() {return cbHtml;});
  });

  return imageRender ? window.LixityDossierImages.restoreMarkdown(resultHtml, imageRender) : resultHtml;
}

function researchDossierBodyHtml(bodyText, dossierContext, actions) {
  var escapedRaw = escapeHtml(bodyText || "");
  var rendered = renderSafeMarkdown(dossierContext?.display_body ?? bodyText ?? "", dossierContext);
  if (dossierContext && dossierContext.image_editable && (dossierContext.editable_sections || []).length) {
    var template = document.createElement("template"); template.innerHTML = rendered;
    template.content.querySelectorAll("[data-dossier-heading]").forEach(function(heading) {
      var action = researchDossierSectionAction(dossierContext, heading.dataset.dossierHeading);
      if (action) heading.insertAdjacentHTML("afterend", action);
    });
    rendered = template.innerHTML;
  }
  return '<div class="research-dossier-body-wrap">' +
    '<div class="research-prose-bar">' +
      (actions || "") +
      '<button type="button" class="ctl ctl-sm research-source-toggle" data-source-toggle>' + escapeHtml(uiLabel("research_show_source")) + '</button>' +
    '</div>' +
    '<div class="research-prose markdown-body research-dossier-body-rendered">' + rendered + '</div>' +
    '<pre class="research-dossier-body-source" hidden>' + escapedRaw + '</pre>' +
  '</div>';
}

function researchDossierPdfContent(detail) {
  var token = researchContextToken();
  if (window.LixitySite.readOnly || document.body.dataset.dossierPdfCapable !== "true" ||
      !token || detail.availability || !detail.id || !detail.project_id ||
      !Number.isInteger(detail.revision) || detail.revision < 1) return null;
  var version = uiFormat("research_revision_number", {revision: detail.revision});
  return {
    action: '<div class="research-record-actions">' +
      '<button type="button" class="ctl ctl-sm" data-dossier-pdf-export data-record-id="' + escapeHtml(detail.id) +
      '" data-record-revision="' + detail.revision + '" data-project-id="' + escapeHtml(detail.project_id) +
      '" data-research-token="' + escapeHtml(token) + '">' + escapeHtml(uiLabel("manuscript_pdf_download")) + '</button>' +
      '<div data-dossier-pdf-status role="status"><p class="ctl-status"></p></div></div>',
    scope: '<p class="ctl-note" data-dossier-pdf-scope>' + escapeHtml(uiFormat("research_dossier_pdf_scope", {version: version})) + '</p>'
  };
}

document.addEventListener("click", async function(event) {
  var button = event.target.closest("[data-dossier-pdf-export]");
  if (!button || button.getAttribute("aria-disabled") === "true") return;
  var token = button.dataset.researchToken;
  var projectId = button.dataset.projectId;
  function isCurrent() {
    return token && token === researchContextToken() && button.isConnected &&
      !button.closest("details:not([open])") && button.getClientRects().length > 0 &&
      (!researchSelectionProjectId || researchSelectionProjectId === projectId);
  }
  if (!isCurrent()) return;
  var status = button.parentElement.querySelector("[data-dossier-pdf-status] .ctl-status");
  var components = window.LixityComponents;
  var revision = button.dataset.recordRevision;
  button.setAttribute("aria-disabled", "true");
  button.setAttribute("aria-busy", "true");
  components.setStatus(status, uiLabel("manuscript_pdf_busy"), "loading");
  try {
    var params = new URLSearchParams({id: button.dataset.recordId, revision: revision, research_token: token});
    var path = API + "/research/dossier-pdf?" + params;
    var filename = "dossier-v" + revision + ".pdf";
    var nativeSave = components.saveExport({path: path, method: "GET"}, filename, isCurrent);
    if (nativeSave) {
      await nativeSave;
      if (isCurrent()) components.setStatus(status, "", "");
      return;
    }
    var response = await window.LixityComponents.request(path);
    var blob = await components.readPdfBlob(response);
    if (!isCurrent()) return;
    var disposition = response.headers.get("Content-Disposition") || "";
    filename = disposition.match(/\bfilename="([A-Za-z0-9._-]+\.pdf)"/i)?.[1] || filename;
    components.downloadBlob(blob, filename);
    components.setStatus(status, uiLabel("manuscript_pdf_success"), "ok");
  } catch (error) {
    var key = error?.serverCode === "stale-context" || error?.status === 410 ? "research_dossier_pdf_stale"
      : error?.status === 404 ? "research_dossier_pdf_unavailable" : "manuscript_pdf_error";
    if (isCurrent()) components.setStatus(status, uiLabel(key), "err");
  } finally {
    button.removeAttribute("aria-disabled");
    button.removeAttribute("aria-busy");
    if (!isCurrent()) components.setStatus(status, "", "");
  }
});

function researchDossierOriginLabel(origin) {
  if (origin === "lixity-manuscript") return uiLabel("research_dossier_origin_lixity");
  if (origin === "manual") return uiLabel("research_dossier_origin_manual");
  return uiLabel("research_dossier_origin_unrecorded");
}

async function compareDossierFile(file, saved) {
  if (file.size > 4 * 1024 * 1024) throw new RangeError();
  var local = new TextDecoder("utf-8", {fatal: true, ignoreBOM: true}).decode(await file.arrayBuffer());
  return local === saved ? uiLabel("research_compare_identical") :
    window.Diff.createTwoFilesPatch(uiLabel("research_show_source"), file.name, saved, local,
      undefined, undefined, {context: 2, timeout: 150}) || uiLabel("research_compare_diff_limit");
}

document.addEventListener("change", async function(event) {
  var input = event.target.closest("[data-compare-dossier]");
  if (!input || !input.files.length) return;
  var file = input.files[0];
  var result = input.closest("details").querySelector("pre");
  result.textContent = "";
  try {
    var report = await compareDossierFile(file, JSON.parse(input.dataset.compareDossier));
    if (input.files[0] === file) result.textContent = report;
  } catch (error) {
    if (input.files[0] === file) result.textContent = uiLabel("research_compare_unavailable");
  }
});

function researchDossierDetailHtml(detail, readOnly, options) {
  options = options || {};
  readOnly = readOnly || window.LixitySite.readOnly;
  var imageContext = Object.assign({}, detail, {image_editable: !readOnly && !detail.availability});
  var reviewAlert = "";
  if (detail.review_needed && detail.decision_reviews && detail.decision_reviews.length) {
    var needed = detail.decision_reviews.filter(function(r) { return r.status === "review_needed"; });
    if (needed.length) {
      reviewAlert = '<div class="research-warning-box">' +
        '<strong>⚠️ ' + escapeHtml(uiLabel("research_review_needed")) + ':</strong> ' +
        needed.map(function(n) {
          var flags = Array.isArray(n.flags) ? n.flags : [];
          return '<div><strong>' + escapeHtml(n.title || uiLabel("research_revision_kind_decision")) + '</strong>' +
            (flags.length ? researchEditorialFlags(flags) :
              '<p>' + escapeHtml(n.reason || uiLabel("research_review_needed_hint")) + '</p>') + '</div>';
        }).join("") +
        (document.getElementById("research-manager") ? '<button type="button" class="ctl" data-research-review-dossier="' + escapeHtml(detail.id) + '">' + escapeHtml(uiLabel("research_tools_review")) + '</button>' : '') + '</div>';
    }
  }
  // A server-supplied reading projection preserves the saved source for editing.
  var attachmentActions = imageContext.image_editable && window.LixityDossierImages ?
    window.LixityDossierImages.actionsHtml(imageContext) : "";
  var bodyHtml = researchDossierBodyHtml(detail.body, imageContext, attachmentActions);
  if (!readOnly && !detail.availability && typeof detail.body === "string" && Number.isInteger(detail.revision)) {
    var compareLabel = uiLabel("research_compare_markdown");
    bodyHtml += '<details><summary>' + escapeHtml(compareLabel) + ' · ' +
      escapeHtml(uiFormat("research_revision_number", {revision: detail.revision})) + '</summary>' +
      '<input type="file" accept=".md,.markdown,text/markdown,text/plain" aria-label="' + escapeHtml(compareLabel) +
      '" data-compare-dossier="' + escapeHtml(JSON.stringify(detail.body)) + '"><pre role="status"></pre></details>';
  }
  var pdf = researchDossierPdfContent(detail);
  var canWithdraw = imageContext.image_editable && researchContextToken() &&
    detail.id && Number.isInteger(detail.revision) && /^[a-f0-9]{64}$/.test(detail.snapshot);
  var withdraw = canWithdraw ? '<button type="button" class="ctl" data-dossier-withdraw' +
    (options.allowWithdraw === false ? ' hidden' : '') + '>' +
    escapeHtml(uiLabel("research_dossier_withdraw")) + '</button>' : "";
  var dossierActions = (pdf?.action || "") +
    (!readOnly && window.LixityDossierCharacter ? window.LixityDossierCharacter.updateHtml(detail) : "") + withdraw;
  var currentManuscript = !options.recordView && !window.LixitySite.readOnly && !detail.availability && researchContextToken();
  var termEvidence = "";
  if (currentManuscript) {
    if (detail.linked_terms_available === true) termEvidence = window.LixityDossierTerms?.html() || "";
    else if (detail.linked_terms_state === "unavailable") {
      termEvidence = '<p class="ctl-note err" role="status">' +
        escapeHtml(uiLabel("research_dossier_linked_terms_unavailable")) + '</p>';
    }
  }
  var quoteReview = currentManuscript && !readOnly && window.LixityManuscriptLinks?.mountDossierQuotes ?
    '<details class="research-details"><summary>' + escapeHtml(uiLabel("research_dossier_quote_review")) + '</summary>' +
    '<p class="ctl-note">' + escapeHtml(uiLabel("research_dossier_quote_scope")) + '</p>' +
    '<button type="button" class="ctl" data-scan-dossier-quotes>' + escapeHtml(uiLabel("research_dossier_quote_scan")) +
    '</button><div class="ctl-group" data-dossier-quote-results aria-live="polite"></div></details>' : "";
  var markup = '<div class="research-dossier-folder"><p class="ctl-note">' +
    escapeHtml(researchDossierOriginLabel(detail.origin)) + '</p>' + reviewAlert +
    (dossierActions ? '<div class="ctl-group research-dossier-toolbar"><div class="row">' +
      dossierActions + '</div>' + (pdf?.scope || "") +
      (canWithdraw ? '<p class="ctl-status" role="status" data-dossier-withdraw-status hidden></p>' : "") + '</div>' : "") +
    (currentManuscript && detail.character_analysis_available === true ? window.LixityDossierCharacter?.html() || "" : "") +
    termEvidence +
    '<section class="research-folder-notes"><h4>' + escapeHtml(uiLabel("research_dossier_saved_body")) + '</h4>' +
    bodyHtml + quoteReview +
    (window.LixityDossierGeography ? window.LixityDossierGeography.html(detail.geography, detail.geography_summary) : "") + '</section>' +
    (!options.recordView && researchContextToken() ? '<section class="research-dossier-claims"><h4>' +
      escapeHtml(uiLabel("research_dossier_claims")) + '</h4><p class="ctl-note">' +
      escapeHtml(uiLabel("research_loading")) + '</p></section>' : '') +
    '<section class="research-folder-citations"><h4>' + escapeHtml(uiLabel("research_citations")) + '</h4>' +
    (document.getElementById("research-manager") ? '<button type="button" class="ctl" data-research-global="sources">' + escapeHtml(uiLabel("research_tab_sources")) + '</button>' : '') +
    ((detail.citations || []).length ? detail.citations.map(function(citation) {
      return researchCitationHtml(citation, !readOnly);
    }).join("") : '<p class="ctl-note">' + escapeHtml(uiLabel("research_revision_no_citations")) + '</p>') +
    '</section>' +
    (options.recordView ? "" : '<details class="research-dossier-actions"><summary>' + escapeHtml(uiLabel("research_dossier_actions")) + '</summary>' +
      (readOnly ? "" : '<div class="row"><button type="button" class="ctl" data-dossier-claim="' + escapeHtml(detail.id) + '">' + escapeHtml(uiLabel("research_claim_heading")) + '</button>' +
      '<button type="button" class="ctl" data-dossier-decision="' + escapeHtml(detail.id) + '">' + escapeHtml(uiLabel("research_decision_heading")) + '</button></div>') +
      '<nav class="row" aria-label="' + escapeHtml(uiLabel("research_folder_global")) + '">' +
      '<span class="ctl-note">' + escapeHtml(uiLabel("research_folder_global")) + '</span>' +
      '<button type="button" class="ctl" data-research-global="claims">' + escapeHtml(uiLabel("research_tab_claims")) + '</button>' +
      '<button type="button" class="ctl" data-research-global="decisions">' + escapeHtml(uiLabel("research_tab_decisions")) + '</button></nav></details>') +
    '</div>';
  return researchDossierContentsHtml(markup);
}

// Local render identity is independent of record identity and authored headings.
var researchDossierContentsSerial = 0;
function researchDossierContentsHtml(markup) {
  var template = document.createElement("template"); template.innerHTML = markup;
  var folder = template.content.firstElementChild, prefix = "dossier-section-" + (++researchDossierContentsSerial) + "-";
  var pdfScope = folder.querySelector("[data-dossier-pdf-scope]");
  if (pdfScope) {
    pdfScope.id = prefix + "pdf";
    folder.querySelector("[data-dossier-pdf-export]").setAttribute("aria-describedby", pdfScope.id);
  }
  if (window.LixityDossierImages) window.LixityDossierImages.addOverview(folder);
  var contents = document.createElement("details"); contents.className = "research-dossier-contents";
  contents.dataset.sectionContents = ""; contents.open = !window.matchMedia("(max-width: 900px)").matches;
  var summary = document.createElement("summary"); summary.textContent = uiLabel("research_sections");
  summary.id = prefix + "contents";
  var nav = document.createElement("nav"); nav.className = "section-navigation";
  nav.dataset.sectionNav = "dossier"; nav.setAttribute("aria-label", uiLabel("research_sections"));
  var list = document.createElement("ul"); nav.appendChild(list); contents.append(summary, nav);
  var levels = [], parents = [list], previous = null, ordinal = 0;
  var targets = folder.querySelectorAll("[data-dossier-evidence], .research-folder-notes, " +
    ".research-dossier-body-rendered h1, .research-dossier-body-rendered h2, .research-dossier-body-rendered h3, " +
    ".research-dossier-body-rendered h4, .research-dossier-body-rendered h5, .research-dossier-body-rendered h6, " +
    ".dossier-geography, .research-dossier-claims, .research-folder-citations");
  targets.forEach(function(target) {
    var depth = 0, text;
    if (target.matches("section, [data-dossier-evidence]")) { levels = []; text = target.querySelector("h4").textContent; }
    else {
      var level = Number(target.tagName.slice(1));
      while (levels.length && levels[levels.length - 1] >= level) levels.pop();
      levels.push(level); depth = levels.length; text = target.textContent;
    }
    target.id = prefix + (++ordinal); target.dataset.sectionTarget = "";
    while (parents.length > depth + 1) parents.pop();
    if (parents.length < depth + 1 && previous) {
      var nested = document.createElement("ul"); previous.appendChild(nested); parents.push(nested);
    }
    var item = document.createElement("li"), link = document.createElement("a");
    link.href = "#" + target.id; link.dataset.jump = "#" + target.id;
    link.dataset.sectionLink = target.id; link.textContent = text;
    item.appendChild(link); parents[parents.length - 1].appendChild(item); previous = item;
  });
  var location = document.createElement("a"); location.className = "research-dossier-location";
  location.dataset.sectionLocation = ""; location.href = "#" + summary.id; location.dataset.jump = "#" + summary.id;
  var label = document.createElement("span"); label.textContent = uiLabel("research_sections");
  var current = document.createElement("span"); current.dataset.sectionCurrent = "";
  location.append(label, current);
  location.title = location.textContent;
  // Establish reading/outline regions before this rendering is accepted. CSS
  // changes their placement without reparenting live source or disclosure DOM.
  var layout = document.createElement("div"); layout.className = "research-dossier-layout";
  var documentBody = document.createElement("div"); documentBody.className = "research-dossier-document";
  documentBody.append.apply(documentBody, Array.from(folder.childNodes));
  layout.append(contents, location, documentBody); folder.appendChild(layout);
  return template.innerHTML;
}

function mountResearchDossierNavigation(host) {
  var nav = host.querySelector('[data-section-nav="dossier"]');
  if (nav && !nav._dossierContents) {
    nav._dossierContents = true;
    nav.addEventListener("click", function(event) {
      var link = event.target.closest("[data-section-link]");
      var target = link && document.getElementById(link.dataset.sectionLink);
      var rendered = target && host.contains(target) && target.closest(".research-dossier-body-rendered");
      if (target && host.contains(target) && target.matches("[data-dossier-evidence]")) target.open = true;
      // Reuse the existing preview toggle before the delegated jump reveals
      // disclosures and scrolls. The decoration owns neither activation nor source state.
      if (rendered && rendered.hidden) {
        var toggle = rendered.parentElement.querySelector("[data-source-toggle]");
        if (toggle) toggle.click();
      }
    });
  }
  if (window.LixitySectionNavigation) window.LixitySectionNavigation.mount(nav, {host: host, location: host.querySelector("[data-section-location]"), onCurrent: function(link) {
    var location = host.querySelector("[data-section-location]");
    var current = location && location.querySelector("[data-section-current]");
    var text = link ? " · " + link.textContent : "";
    if (current && current.textContent !== text) current.textContent = text;
    if (location && location.title !== location.textContent) location.title = location.textContent;
  }});
}

function renderDossierClaimItem(claim, linked, detail, linksAvailable, canOpenLinks) {
  var confidence = ["evidenced", "disputed"].includes(claim.confidence) ? claim.confidence : "hypothetical";
  var badge = confidence === "evidenced" ? "badge-success" : confidence === "disputed" ? "badge-warning" : "badge-neutral";
  var usageText = escapeHtml(linked.length ? uiCountFormat("research_manuscript_quote_count", linked.length) : uiLabel("research_manuscript_quote_none"));
  var usage = linksAvailable ? '<p class="ctl-note" data-dossier-text-association>' +
    (canOpenLinks && linked.length ? '<button type="button" class="ctl ctl-sm" data-manuscript-link-count="' + linked.length +
      '" data-manuscript-links-claim="' + escapeHtml(claim.id) + '" data-manuscript-links-dossier="' + escapeHtml(detail.id) + '">' + usageText + '</button>' :
      '<span data-manuscript-link-count="' + linked.length + '">' + usageText + '</span>') + '</p>' :
    '<p class="ctl-note">' + escapeHtml(uiLabel("research_manuscript_quote_unavailable")) + '</p>';
  if (Number.isSafeInteger(claim.source_support_links) && claim.source_support_links >= 0)
    usage += '<p class="ctl-note">' + escapeHtml(uiLabel("research_claim_source_support") + " · " +
      claim.source_support_links) + '</p>';
  if (linked.some(function(link) { return link.claim_changed || link.claim_withdrawn; }))
    usage += '<p class="ctl-note" data-dossier-text-association>' + escapeHtml(uiLabel("research_manuscript_quote_review")) + '</p>';
  if (linked.some(function(link) { return link.dossier_revision !== detail.revision; }))
    usage += '<p class="ctl-note" data-dossier-text-association data-dossier-version-review>' + escapeHtml(uiLabel("research_manuscript_quote_dossier_version")) + '</p>';
  return '<li><strong>' + escapeHtml(claim.title || uiLabel("research_revision_kind_claim")) + '</strong>' +
    '<div class="row"><span class="research-badge ' + badge + '">' +
    escapeHtml(uiLabel("research_confidence_" + confidence)) + '</span>' +
    '<span class="ctl-note" data-claim-revision="' + Number(claim.revision) + '">' +
    escapeHtml(uiFormat("research_revision_number", {revision: claim.revision})) + '</span>' +
    '<button type="button" class="ctl ctl-sm" data-research-history="claim" data-record-id="' +
    escapeHtml(claim.id) + '">' + escapeHtml(uiLabel("research_claim_open")) + '</button></div>' + usage + '</li>';
}

// This reverse list projects current Claim.dossier_ref associations and
// counts explicitly retained links against their pinned dossier association.
// It never infers unwritten prose use or reconstructs historical dossier claims.
async function enhanceResearchDossierClaims(host, detail, stillCurrent, onTextAssociations) {
  mountResearchDossierNavigation(host);
  // A return reuses this accepted rendering, never a newer dossier selected
  // by title or an element left behind by a failed or superseded read.
  var context = researchReadContext();
  var reading = {id: detail.id, revision: detail.revision, title: detail.title,
    projectId: detail.project_id, snapshot: detail.snapshot, root: host};
  host._dossierReading = reading;
  host.dataset.dossierReading = detail.id;
  reading.current = function() {
    return host.isConnected && host._dossierReading === reading &&
      context.projectId === researchSelectionProjectId && context.token === researchContextToken() &&
      detail.project_id === researchSelectionProjectId && (!stillCurrent || stillCurrent());
  };
  window.LixityManuscriptLinks?.mountDossierQuotes?.(host, detail, reading.current);
  if (window.LixityDossierCharacter) window.LixityDossierCharacter.mount(host, detail, reading);
  if (window.LixityDossierTerms) window.LixityDossierTerms.mount(host, detail, reading);
  var slot = host.querySelector(".research-dossier-claims");
  if (!slot || !researchContextToken() || !detail.id || !detail.project_id) return;
  var serial = slot._claimsRead = (slot._claimsRead || 0) + 1;
  function current() {
    return slot.isConnected && host.contains(slot) && serial === slot._claimsRead &&
      context.token === researchContextToken() &&
      (!researchSelectionProjectId || researchSelectionProjectId === detail.project_id) &&
      (!stillCurrent || stillCurrent());
  }
  slot.setAttribute("aria-busy", "true");
  var results = await Promise.all([
    researchApiGet("research/claims?dossier_id=" + encodeURIComponent(detail.id)),
    researchApiGet("research/manuscript-links")
  ]);
  var data = results[0], manuscriptLinks = results[1];
  if (!current()) return;
  slot.setAttribute("aria-busy", "false");
  var heading = '<h4>' + escapeHtml(uiLabel("research_dossier_claims")) + '</h4>';
  if (!data.ok || data.project_id !== detail.project_id || !Array.isArray(data.claims)) {
    slot.innerHTML = heading + '<p class="ctl-note" role="status">' +
      escapeHtml(data.message || uiLabel("research_load_claims_failed")) + '</p>' +
      '<button type="button" class="ctl ctl-sm">' + escapeHtml(uiLabel("research_dossier_claims_retry")) + '</button>';
    slot.querySelector("button").addEventListener("click", function() {
      enhanceResearchDossierClaims(host, detail, stillCurrent, onTextAssociations);
    });
    return;
  }
  // The API filters the stored reference; reject unrelated rows defensively.
  var claims = data.claims.filter(function(claim) { return claim.dossier_id === detail.id; });
  var linksAvailable = manuscriptLinks.ok && manuscriptLinks.project_id === detail.project_id &&
    manuscriptLinks.snapshot === data.snapshot && Array.isArray(manuscriptLinks.links);
  var canOpenLinks = window.LixityManuscriptLinks && typeof window.LixityManuscriptLinks.review === "function";
  var dossierLinks = linksAvailable ? manuscriptLinks.links.filter(function(link) {
    return link.state === "active" && link.dossier_id === detail.id;
  }) : [];
  var dossierRoute = canOpenLinks && dossierLinks.length ? '<p data-dossier-text-association><button type="button" class="ctl" data-manuscript-links-dossier="' +
    escapeHtml(detail.id) + '">' + escapeHtml(uiCountFormat("research_manuscript_quote_count", dossierLinks.length)) + '</button></p>' : '';
  var linksByClaim = new Map();
  dossierLinks.forEach(function(link) {
    if (!linksByClaim.has(link.claim_id)) linksByClaim.set(link.claim_id, []);
    linksByClaim.get(link.claim_id).push(link);
  });
  var claimEntries = claims.map(function(claim) {
    var linked = linksByClaim.get(claim.id) || [];
    var needsReview = linked.some(function(link) {
      return link.claim_changed || link.claim_withdrawn || link.dossier_revision !== detail.revision;
    });
    return {claim: claim, linked: linked, needsReview: needsReview};
  });
  var visibleEntries = claimEntries;
  var foldedEntries = [];
  if (claimEntries.length > 4) {
    var prioritized = claimEntries.filter(function(entry) { return entry.needsReview; })
      .concat(claimEntries.filter(function(entry) { return !entry.needsReview; }));
    var visibleCount = Math.max(3, claimEntries.filter(function(entry) { return entry.needsReview; }).length);
    visibleEntries = prioritized.slice(0, visibleCount);
    foldedEntries = prioritized.slice(visibleCount);
  }
  var claimsHtml = '<p class="ctl-note">' + escapeHtml(uiLabel("research_dossier_claims_empty")) + '</p>';
  if (claims.length) {
    claimsHtml = '<ul class="research-dossier-claims-list">' +
      visibleEntries.map(function(entry) { return renderDossierClaimItem(entry.claim, entry.linked, detail, linksAvailable, canOpenLinks); }).join("") +
      '</ul>';
    if (foldedEntries.length) {
      var moreWord = uiLabel("research_sections_more") || "more";
      claimsHtml += '<details class="research-details" data-dossier-claims-more><summary>+' +
        foldedEntries.length + ' ' + escapeHtml(moreWord) + '</summary>' +
        '<ul class="research-dossier-claims-list">' +
        foldedEntries.map(function(entry) { return renderDossierClaimItem(entry.claim, entry.linked, detail, linksAvailable, canOpenLinks); }).join("") +
        '</ul></details>';
    }
  }
  slot.innerHTML = heading + '<p class="ctl-note">' + escapeHtml(uiLabel("research_dossier_claims_hint")) + '</p>' +
    dossierRoute + claimsHtml;
  if (onTextAssociations) onTextAssociations(dossierLinks.length > 0);
}

function researchDossierSectionAction(detail, section) {
  if (window.LixitySite.readOnly) return "";
  if (!(detail.editable_sections || []).includes(section)) return "";
  return '<div class="row research-section-actions"><button type="button" class="ctl ctl-sm" aria-label="' +
    escapeHtml(uiLabel("research_section_edit") + ': ' + section).replace(/"/g, "&quot;") + '" data-research-revise="dossier" data-record-id="' +
    escapeHtml(detail.id) + '" data-dossier-section="' + escapeHtml(section).replace(/"/g, "&quot;") +
    '" data-base-revision="' + Number(detail.revision) + '">' + escapeHtml(uiLabel("research_section_edit")) + '</button></div>';
}

document.addEventListener("lixity:dossier-image-saved", async function(event) {
  var accepted = event.detail;
  if (!accepted || !accepted.record) return;
  var previousFocus = document.activeElement;
  var restoreFocus = previousFocus === document.body ||
    previousFocus && previousFocus.dataset.dossierAddImage === accepted.record.id;
  function movedFocus(event) {
    if (event.target !== previousFocus && event.target !== document.body) restoreFocus = false;
  }
  function movedPointer(event) {
    if (previousFocus === document.body || !previousFocus.contains(event.target)) restoreFocus = false;
  }
  document.addEventListener("focusin", movedFocus);
  document.addEventListener("pointerdown", movedPointer);
  try {
  // These list refreshes preserve form values, filter input and selected IDs.
  // The shared revision editor keeps its independent unsaved drafts.
  await Promise.all([refreshResearchSources(null, accepted.capture && accepted.capture.source_id, true),
    refreshResearchDossiers(null, accepted.record.id, true), refreshResearchProjectInfo()]);
  var detail = await researchApiGet("research/dossiers?id=" + encodeURIComponent(accepted.record.id));
  if (!detail.ok || detail.project_id !== accepted.project_id) return;
  var summary = Array.from(document.querySelectorAll('#research-dossiers-list [data-research-detail="dossier"]')).find(function(button) {
    return button.dataset.recordId === accepted.record.id;
  });
  if (!summary) return;
  summary.parentElement.open = true;
  var host = summary.parentElement.querySelector(".research-details-body");
  host.innerHTML = researchDossierDetailHtml(detail);
  enhanceResearchDossierClaims(host, detail, function() { return summary.parentElement.open; });
  var add = host.querySelector("[data-dossier-add-image]");
  if (add && restoreFocus && (document.activeElement === previousFocus || document.activeElement === document.body)) add.focus();
  researchStatus(uiLabel(accepted.capture && ["application/pdf", "video/mp4", "video/webm"].includes(accepted.capture.media_type) ? "media_saved" : "image_saved"), true);
  } finally {
    document.removeEventListener("focusin", movedFocus);
    document.removeEventListener("pointerdown", movedPointer);
  }
});

// Research workspace: passage selection, evidence drafts, citations, Zotero.
// Split of the former research.js; _JS_FILES concatenates the parts in
// the original order, so load-time behaviour is unchanged.
var researchPassageContexts = Object.create(null);
var researchSelectionProjectId = null;
var researchProjectStatusRead = 0;
var researchEvidenceDraft = null;
var researchEvidenceReview = null;
var researchClaimChoices = Object.create(null);
var researchClaimsSnapshot = null;
var researchClaimsRead = 0;
var researchProjectionRead = 0;
var researchSearchRead = 0;
var researchRelationPending = false;

function researchReadContext() {
  return {projectId: researchSelectionProjectId, token: researchContextToken()};
}

function acceptResearchContext(context, data) {
  return context.projectId === researchSelectionProjectId && context.token === researchContextToken() &&
    (!data.project_id || data.project_id === researchSelectionProjectId);
}

function reviewedEvidenceClaim() {
  var field = document.getElementById("r-link-claim-select");
  var claim = field && researchClaimChoices[field.value];
  return claim && researchClaimsSnapshot ? {claimId: claim.id, revision: claim.revision,
    snapshot: researchClaimsSnapshot, projectId: researchSelectionProjectId, token: researchContextToken()} : null;
}

document.addEventListener("change", function(event) {
  if (event.target.id === "r-link-claim-select") {
    if (researchEvidenceDraft && researchEvidenceReview && event.target.value !== researchEvidenceReview.claimId) {
      event.target.value = researchEvidenceReview.claimId;
      researchStatus(uiLabel("research_evidence_draft_preserved"), false);
      return;
    }
    researchEvidenceReview = reviewedEvidenceClaim();
  }
});

function selectionPlainText(text) {
  var container = document.createElement("div");
  container.innerHTML = renderSafeMarkdown(text || "");
  return container.textContent.replace(/\s+/g, " ").trim();
}

function researchSourceSelection(host) {
  var detail = host && host._selectionDetail;
  var selection = window.getSelection();
  if (!detail || !host.isConnected || !host.getClientRects().length ||
      detail.projectId !== researchSelectionProjectId || !selection ||
      selection.rangeCount !== 1 || selection.isCollapsed) return null;
  var range = selection.getRangeAt(0);
  function element(node) {return node.nodeType === 1 ? node : node.parentElement;}
  var start = element(range.startContainer), end = element(range.endContainer);
  var root = start && start.closest(".research-source-doc-rendered, .research-source-doc-raw");
  if (!root || !host.contains(root) || root.hidden || !root.getClientRects().length ||
      !end || end.closest(".research-source-doc-rendered, .research-source-doc-raw") !== root) return null;
  var quote = range.toString().trim();
  if (!quote) return null;
  var candidates;
  if (root.classList.contains("research-source-doc-raw")) {
    var prefix = document.createRange();
    prefix.selectNodeContents(root); prefix.setEnd(range.startContainer, range.startOffset);
    var first = Array.from(prefix.toString()).length;
    // API passage offsets count Unicode codepoints, rather than UTF-16 units.
    var last = first + Array.from(range.toString()).length;
    candidates = detail.passages.filter(function(passage) {
      return passage.start <= first && passage.end >= last;
    });
  } else {
    var block = start.closest("p, li, pre, h1, h2, h3, h4, h5, h6");
    if (!block || !root.contains(block) || end.closest("p, li, pre, h1, h2, h3, h4, h5, h6") !== block) return null;
    var context = block.textContent.replace(/\s+/g, " ").trim();
    var selected = quote.replace(/\s+/g, " ");
    candidates = detail.passages.filter(function(passage) {
      return passage.plain.indexOf(selected) >= 0 && passage.plain.indexOf(context) >= 0;
    });
  }
  if (candidates.length !== 1) return null;
  return {passage: candidates[0], quote: quote, detail: detail};
}

function clearResearchSourceSelections() {
  document.querySelectorAll(".selection-toolbar").forEach(function(toolbar) {
    toolbar.querySelector(".selection-use").disabled = true;
    toolbar.querySelector(".selection-reading").textContent = uiLabel("selection_hint");
  });
}

function updateResearchSourceSelection() {
  document.querySelectorAll(".selection-toolbar").forEach(function(toolbar) {
    var selected = researchSourceSelection(toolbar.parentElement);
    toolbar.querySelector(".selection-use").disabled = !selected;
    toolbar.querySelector(".selection-reading").textContent = uiLabel(selected ? "selection_ready" : "selection_invalid");
  });
}
document.addEventListener("selectionchange", updateResearchSourceSelection);
document.addEventListener("pointerdown", function(event) {
  if (event.target.closest(".selection-use")) event.preventDefault();
});

function researchEvidenceDraftHost() {
  var passage = document.getElementById("r-link-passage-id");
  if (!passage) return null;
  var host = document.getElementById("research-evidence-draft");
  if (!host) {
    host = document.createElement("div"); host.id = "research-evidence-draft";
    host.className = "selection-draft"; host.hidden = true;
    host.setAttribute("aria-live", "polite");
    passage.parentElement.before(host);
  }
  return host;
}

function discardResearchEvidenceDraft() {
  researchEvidenceDraft = null;
  researchEvidenceReview = null;
  var passage = document.getElementById("r-link-passage-id");
  if (passage) passage.value = "";
  var host = document.getElementById("research-evidence-draft");
  if (host) {host.replaceChildren(); host.hidden = true;}
}
document.addEventListener("input", function(event) {
  if (event.target.id !== "r-link-passage-id" || !researchEvidenceDraft ||
      event.target.value.trim() === researchEvidenceDraft.passageId) return;
  researchEvidenceDraft = null;
  var host = document.getElementById("research-evidence-draft");
  if (host) {host.replaceChildren(); host.hidden = true;}
});

function prepareResearchEvidenceDraft(passageId, quote, context) {
  var passage = document.getElementById("r-link-passage-id");
  var host = researchEvidenceDraftHost();
  if (!passage || !host || !context || context.availability === "withdrawn" || context.error) return;
  if (context.project_id && context.project_id !== researchSelectionProjectId) return;
  if (researchEvidenceDraft && (researchEvidenceDraft.passageId !== passageId || researchEvidenceDraft.quote !== quote)) {
    researchStatus(uiLabel("research_evidence_draft_preserved"), false);
    switchActiveView("research");
    showResearchTab(document.querySelector('[data-rtab="claims"]'));
    revealDisclosures(host);
    var clear = host.querySelector("button");
    if (clear) clear.focus();
    return;
  }
  researchEvidenceDraft = {passageId: passageId, quote: quote, projectId: researchSelectionProjectId, token: researchContextToken(),
    sourceSnapshot: context.snapshot || null};
  if (!researchEvidenceReview) researchEvidenceReview = reviewedEvidenceClaim();
  passage.value = passageId;
  host.replaceChildren(); host.hidden = false;
  function field(tag, className, value) {
    var node = document.createElement(tag); node.className = className;
    node.textContent = value; host.appendChild(node);
  }
  field("p", "ctl-note", context.source_title || "");
  if (quote) {
    field("strong", "selection-label", uiLabel("selection_quote"));
    field("blockquote", "selection-quote", quote);
  }
  field("strong", "selection-label", uiLabel("selection_context"));
  field("blockquote", "selection-context", context.verbatim || "");
  field("p", "ctl-note", uiLabel("selection_pin_help"));
  var discard = document.createElement("button"); discard.type = "button"; discard.className = "ctl";
  discard.textContent = uiLabel("selection_clear");
  discard.addEventListener("click", discardResearchEvidenceDraft); host.appendChild(discard);
  switchActiveView("research");
  document.querySelector('[data-rtab="claims"]').click();
  revealDisclosures(document.getElementById("r-link-claim-select"));
  document.getElementById("r-link-claim-select").focus();
}

researchEvidenceDraftHost();
document.addEventListener("click", function(event) {
  var button = event.target.closest(".selection-use");
  if (!button || button.disabled) return;
  var selected = researchSourceSelection(button.closest(".research-details-body"));
  if (!selected) {clearResearchSourceSelections(); return;}
  prepareResearchEvidenceDraft(selected.passage.id, selected.quote, {
    source_title: selected.detail.title, verbatim: selected.passage.verbatim, availability: "available"});
  clearResearchSourceSelections();
});

function researchPassageActions(passageId, context) {
  if (context) researchPassageContexts[passageId] = context;
  return '<div class="row research-passage-actions">' +
    '<button type="button" class="ctl" data-use-passage="claim" data-passage-id="' + escapeHtml(passageId) + '">' + escapeHtml(uiLabel("research_use_for_claim")) + '</button>' +
    '<button type="button" class="ctl" data-use-passage="dossier" data-passage-id="' + escapeHtml(passageId) + '">' + escapeHtml(uiLabel("research_use_for_dossier")) + '</button></div>';
}

function researchCitationHtml(cite, interactive) {
  if (window.LixitySite.readOnly) interactive = false;
  var unavailable = Boolean(cite.error) || !["available", "withdrawn"].includes(cite.availability);
  var withdrawn = cite.availability === "withdrawn";
  var availability = unavailable ? uiLabel("research_evidence_unavailable") : (withdrawn ? uiLabel("research_evidence_withdrawn_context") : uiLabel("research_evidence_retained_unreviewed"));
  var sourceVersion = "";
  if (Number.isInteger(cite.source_sequence) && cite.source_sequence > 0) {
    sourceVersion = ' · ' + uiLabel("research_search_source_version") + ': ' +
      uiFormat("research_revision_number", {revision: cite.source_sequence});
  }
  var relation = ["supports", "contradicts", "qualifies", "contextualizes"].includes(cite.evidence_relation)
    ? '<div class="ctl-note">' + escapeHtml(uiLabel("research_relation_field") + ': ' + uiLabel("research_relation_" + cite.evidence_relation)) + '</div>' : "";
  return '<div class="research-passage-card">' +
    '<span class="research-badge ' + (unavailable || withdrawn ? 'badge-warning' : 'badge-neutral') + '">' + escapeHtml(availability) + '</span>' +
    '<div class="ctl-note">' + escapeHtml(researchRecordLabel({title:cite.source_title}, "source") + sourceVersion) + '</div>' +
    relation + '<div class="research-passage-quote">' + (!unavailable && cite.verbatim ? escapeHtml(cite.verbatim) : escapeHtml(uiLabel("research_no_quote"))) + '</div>' +
    (cite.evidence_link_id ? '<div class="ctl-note">' + escapeHtml(uiLabel("research_revision_kind_evidence_link")) + ': ' +
      escapeHtml(uiFormat("research_revision_number", {revision: cite.evidence_link_revision})) +
      ' · ' + escapeHtml(uiLabel("research_revision_kind_claim")) + ' · ' +
      escapeHtml(uiFormat("research_revision_number", {revision: cite.claim_revision})) + '</div>' : '') +
    (interactive !== false && !unavailable && !withdrawn && cite.passage_id ? researchPassageActions(cite.passage_id, cite) : '') +
    '</div>';
}

function researchDetailsControl(kind, id) {
  return '<details class="research-details"><summary data-research-detail="' + kind + '" data-record-id="' + escapeHtml(id) + '">' + escapeHtml(uiLabel("research_view_details")) + '</summary><div class="research-details-body"></div></details>';
}

function researchRevisionActions(kind, id) {
  var attrs = ' data-record-id="' + escapeHtml(id) + '"';
  return '<div class="research-record-actions">' +
    (!window.LixitySite.readOnly ? '<button type="button" class="ctl ctl-compact" data-research-revise="' + kind + '"' + attrs + '>' + escapeHtml(uiLabel("research_revision_edit")) + '</button>' : '') +
    '<button type="button" class="ctl ctl-compact" data-research-history="' + kind + '"' + attrs + '>' + escapeHtml(uiLabel("research_revision_history")) + '</button>' +
    '</div>';
}

// Zotero remains an external catalogue. Only explicit captures enter evidence storage.
var zoteroProjectId = null;
var zoteroSelection = null;
var zoteroNextRequest = null;
var zoteroRequestSerial = 0;

function zoteroLibraryIdentity(library) {
  return /^users\/(0|[1-9]\d*)$/.test(library || "") ? "users/0" : library;
}

function zoteroOpenLink(library, key, quiet) {
  if (window.LixitySite.readOnly) return "";
  if (!/^[A-Z0-9]{8}$/.test(key || "") || !/^(users\/\d+|groups\/[1-9]\d*)$/.test(library || "")) return "";
  var prefix = library.startsWith("groups/") ? library : "library";
  var href = 'zotero://select/' + prefix + '/items/' + key;
  if (quiet) {
    // Dense lists show a quiet catalogue link instead of a button on every card.
    return '<a class="research-zotero-link" href="' + href + '" title="' +
      escapeHtml(uiLabel("zotero_open")) + '">' + escapeHtml(uiLabel("zotero_open")) + ' ↗</a>';
  }
  return '<a class="ctl" href="' + href + '">' + escapeHtml(uiLabel("zotero_open")) + '</a>';
}

function clearZoteroSelection() {
  zoteroRequestSerial++;
  zoteroSelection = null;
  zoteroNextRequest = null;
  var host = document.getElementById("r-zotero-results");
  if (host) {
    if (window.LixityZoteroResults) window.LixityZoteroResults.clear(host);
    else host.textContent = "";
  }
  var retention = document.getElementById("r-zotero-retention");
  if (retention) retention.checked = false;
}

function zoteroSetMessage(host, text) {
  // Messages render through the component as well: writing text nodes next to
  // a preact tree leaves residues that the next patch cannot account for.
  window.LixityZoteroResults.render(host, {message: text});
}

async function browseZotero(request) {
  var serial = ++zoteroRequestSerial;
  var host = document.getElementById("r-zotero-results");
  zoteroSetMessage(host, uiLabel("research_loading"));
  var result = await researchApiPost("research-zotero", request);
  if (serial !== zoteroRequestSerial || request.project_id !== zoteroProjectId) return;
  if (!result.ok) { zoteroSetMessage(host, result.message || uiLabel("research_search_failed")); return; }
  zoteroSelection = {request: request, result: result};
  zoteroNextRequest = result.next_start === null || result.next_start === undefined ? null : Object.assign({}, request, {start: result.next_start});
  var items = (result.attachments || result.items || []).map(function(item) {
    var capture = (result.captures || []).find(function(c) {
      return c.server_id === result.server_id && zoteroLibraryIdentity(c.library) === zoteroLibraryIdentity(request.library) && c.attachment_key === item.key;
    });
    return {key: item.key, version: item.version, data: item.data || {}, capture: capture || null};
  });
  if (!items.length && !result.item) {
    zoteroSetMessage(host, uiCountFormat("research_hits_count", 0));
    return;
  }
  // Rendering lives in the component layer (assets/zotero-results.js).
  window.LixityZoteroResults.render(host, {
    library: request.library,
    item: result.item || null,
    items: items,
    serverId: result.server_id || null,
    next: zoteroNextRequest !== null,
  });
}

document.addEventListener("change", function(event) {
  if (["r-zotero-library", "r-zotero-collection"].includes(event.target.id)) {
    clearZoteroSelection();
    if (event.target.id === "r-zotero-library") {
      document.getElementById("r-zotero-collection").innerHTML = '<option value="">' + escapeHtml(uiLabel("zotero_all")) + '</option>';
      document.getElementById("r-zotero-collections").dataset.start = "0";
    }
  }
});

document.addEventListener("click", async function(event) {
  var button = event.target.closest("#r-zotero-browse, #r-zotero-collections, #r-zotero-more, [data-zotero-item], [data-zotero-capture]");
  if (!button || button.disabled || !zoteroProjectId) return;
  button.disabled = true;
  try {
    var request = {project_id: zoteroProjectId, library: document.getElementById("r-zotero-library").value.trim()};
    if (button.id === "r-zotero-collections") {
      request.mode = "collections";
      request.start = Number(button.dataset.start || 0);
      var collections = await researchApiPost("research-zotero", request);
      if (!collections.ok) { researchStatus(collections.message, false); return; }
      if (request.project_id !== zoteroProjectId || request.library !== document.getElementById("r-zotero-library").value.trim()) return;
      var select = document.getElementById("r-zotero-collection");
      if (!request.start) select.innerHTML = '<option value="">' + escapeHtml(uiLabel("zotero_all")) + '</option>';
      (collections.collections || []).forEach(function(c) { select.add(new Option(c.data.name, c.key)); });
      button.dataset.start = String(collections.next_start || 0);
      button.textContent = uiLabel(collections.next_start ? "zotero_more" : "zotero_collections");
    } else if (button.id === "r-zotero-browse") {
      request.query = document.getElementById("r-zotero-query").value.trim();
      request.collection_key = document.getElementById("r-zotero-collection").value || null;
      await browseZotero(request);
    } else if (button.id === "r-zotero-more") {
      if (zoteroNextRequest) await browseZotero(zoteroNextRequest);
    } else if (zoteroSelection) {
      var selection = zoteroSelection;
      var items = selection.result.attachments || selection.result.items || [];
      var item = items[Number(button.dataset.zoteroItem || button.dataset.zoteroCapture)];
      if (!item) return;
      if (button.hasAttribute("data-zotero-item")) {
        await browseZotero({project_id: selection.request.project_id, library: selection.request.library, item_key: item.key});
      } else {
        if (!document.getElementById("r-zotero-retention").checked) { researchStatus(uiLabel("research_retention_required"), false); return; }
        var captured = (selection.result.captures || []).find(function(c) {
          return c.server_id === selection.result.server_id && zoteroLibraryIdentity(c.library) === zoteroLibraryIdentity(selection.request.library) && c.attachment_key === item.key;
        });
        var response = await researchApiPost("research-zotero-ingest", {project_id: selection.request.project_id,
          library: selection.request.library, attachment_key: item.key, expected_server_id: selection.result.server_id,
          source_id: captured ? captured.source_id : null, allow_retention: true});
        if (selection.request.project_id !== zoteroProjectId) return;
        var captureMessage = response.ok ? uiLabel("research_ingest_complete") : response.message;
        if (response.ok && Array.isArray(response.warnings) && response.warnings.length) {
          captureMessage += " " + response.warnings.join(" ");
        }
        researchStatus(captureMessage, response.ok);
        if (response.ok) {
          document.getElementById("r-zotero-retention").checked = false;
          await refreshResearchSources(null, null, true);
          await browseZotero(selection.request);
        }
      }
    }
  } finally { button.disabled = false; }
});


// Research workspace: list filtering, sources, dossiers, timeline, claims, decisions.
// Split of the former research.js; _JS_FILES concatenates the parts in
// the original order, so load-time behaviour is unchanged.
var RESEARCH_LIST_PAGE_SIZE = 40;
var RESEARCH_DOSSIER_PAGE_SIZE = 12;
var researchWindowState = {
  sources: {items: [], limit: RESEARCH_LIST_PAGE_SIZE},
  dossiers: {items: [], limit: RESEARCH_DOSSIER_PAGE_SIZE},
  claims: {items: [], limit: RESEARCH_LIST_PAGE_SIZE, filter: "all"},
  decisions: {items: [], limit: RESEARCH_LIST_PAGE_SIZE, filter: "all"}
};

function renderWindowedResearchList(kind, listHost, items, emptyMessage) {
  var moreHost = document.getElementById("research-" + kind + "-more");
  if (!items.length) {
    if (emptyMessage) LixityResearchCards.render(listHost, {message: emptyMessage});
    else LixityResearchCards.render(listHost, {items: []});
    if (moreHost) {
      moreHost.hidden = true;
      moreHost.replaceChildren();
    }
    return;
  }
  var state = researchWindowState[kind] || {limit: RESEARCH_LIST_PAGE_SIZE};
  var limit = state.limit || RESEARCH_LIST_PAGE_SIZE;
  var visible = items.slice(0, limit);
  var remaining = items.length - visible.length;
  LixityResearchCards.render(listHost, {items: visible});
  if (moreHost) {
    if (remaining > 0) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "ctl ctl-sm";
      btn.dataset.researchShowMore = kind;
      btn.textContent = uiLabel("research_show_more") + " (+" + remaining + ")";
      moreHost.replaceChildren(btn);
      moreHost.hidden = false;
    } else {
      moreHost.hidden = true;
      moreHost.replaceChildren();
    }
  }
}

function syncResearchTagCloud(kind, query) {
  var host = document.getElementById("r-filter-" + kind + "-tags");
  if (!host) return;
  var active = String(query || "").trim().toLowerCase();
  host.querySelectorAll("[data-cloud-tag]").forEach(function(btn) {
    var match = Boolean(active) && btn.dataset.cloudTag.toLowerCase() === active;
    btn.classList.toggle("active", match);
    btn.setAttribute("aria-pressed", String(match));
  });
}

function syncResearchFilterTags(kind, query) {
  var list = document.getElementById("research-" + kind + "-list");
  if (!list) return;
  var active = String(query || "").trim().toLowerCase();
  list.querySelectorAll("[data-filter-tag]").forEach(function(btn) {
    var match = Boolean(active) && String(btn.dataset.filterTag || "").trim().toLowerCase() === active;
    btn.classList.toggle("active", match);
    btn.setAttribute("aria-pressed", String(match));
  });
}

function renderResearchTagCloud(kind, records) {
  var host = document.getElementById("r-filter-" + kind + "-tags");
  if (!host) return;
  var counts = Object.create(null);
  (records || []).forEach(function(item) {
    (item.tags || []).forEach(function(raw) {
      var tag = String(raw || "").trim();
      if (tag) counts[tag] = (counts[tag] || 0) + 1;
    });
  });
  var tags = Object.keys(counts).sort(function(a, b) {
    return counts[b] - counts[a] || a.localeCompare(b);
  }).slice(0, 20);
  if (!tags.length) {
    host.hidden = true;
    host.replaceChildren();
    return;
  }
  var frag = document.createDocumentFragment();
  tags.forEach(function(tag) {
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "research-tag";
    btn.dataset.cloudKind = kind;
    btn.dataset.cloudTag = tag;
    btn.setAttribute("aria-pressed", "false");
    btn.textContent = tag + " (" + counts[tag] + ")";
    frag.appendChild(btn);
  });
  host.replaceChildren(frag);
  host.hidden = false;
  var input = document.getElementById("r-filter-" + kind);
  syncResearchTagCloud(kind, input ? input.value : "");
}

function filterResearchList(kind) {
  var input = document.getElementById("r-filter-" + kind);
  var list = document.getElementById("research-" + kind + "-list");
  var status = document.getElementById("r-filter-" + kind + "-status");
  if (!input || !list || !status) return;
  var query = input.value.trim();
  var normalized = query.toLowerCase();
  var state = researchListRefreshes[kind];
  // Keep a query and its focus available when the last record disappears.
  input.hidden = Boolean(state && state.count === 0 && !normalized && document.activeElement !== input);
  syncResearchTagCloud(kind, query);
  if ((kind === "sources" || kind === "dossiers") && researchWindowState[kind].items.length) {
    var windowKind = researchWindowState[kind];
    var windowPageSize = kind === "dossiers" ? RESEARCH_DOSSIER_PAGE_SIZE : RESEARCH_LIST_PAGE_SIZE;
    windowKind.limit = windowKind.limit || windowPageSize;
    var allItems = windowKind.items;
    var limit = windowKind.limit;
    if (allItems.length <= limit) {
      // All items fit in the current window: ensure all are rendered once and
      // filter in-place via `card.hidden` so open details/DOM state survive.
      if (list.querySelectorAll(".research-card").length !== allItems.length) {
        renderWindowedResearchList(kind, list, allItems, null);
      }
      var domCards = list.querySelectorAll(".research-card[data-filter-text]");
      var domMatches = 0;
      domCards.forEach(function(card) {
        card.hidden = Boolean(normalized) && !card.dataset.filterText.includes(normalized);
        if (!card.hidden) domMatches++;
      });
      status.hidden = !normalized || !domCards.length || domMatches > 0;
      status.textContent = status.hidden ? "" : uiFormat("research_no_hits", {query: query});
      syncResearchFilterTags(kind, query);
      return;
    }
    var matched = normalized
      ? allItems.filter(function(item) { return item.filterText && item.filterText.includes(normalized); })
      : allItems;
    renderWindowedResearchList(kind, list, matched, null);
    list.querySelectorAll(".research-card[data-filter-text]").forEach(function(card) {
      card.hidden = false;
    });
    status.hidden = !normalized || !allItems.length || matched.length > 0;
    status.textContent = status.hidden ? "" : uiFormat("research_no_hits", {query: query});
    syncResearchFilterTags(kind, query);
    return;
  }
  var cards = list.querySelectorAll(".research-card[data-filter-text]");
  var matches = 0;
  cards.forEach(function(card) {
    card.hidden = Boolean(normalized) && !card.dataset.filterText.includes(normalized);
    if (!card.hidden) matches++;
  });
  status.hidden = !normalized || !cards.length || matches > 0;
  status.textContent = status.hidden ? "" : uiFormat("research_no_hits", {query: query});
  syncResearchFilterTags(kind, query);
}

document.addEventListener("input", function(event) {
  if (event.target.id === "r-filter-sources") {
    researchWindowState.sources.limit = RESEARCH_LIST_PAGE_SIZE;
    filterResearchList("sources");
  }
  if (event.target.id === "r-filter-dossiers") {
    researchWindowState.dossiers.limit = RESEARCH_DOSSIER_PAGE_SIZE;
    filterResearchList("dossiers");
  }
});

document.addEventListener("keydown", function(event) {
  if (event.key !== "Escape" || event.defaultPrevented || event.isComposing) return;
  var input = event.target;
  if ((input.id !== "r-filter-sources" && input.id !== "r-filter-dossiers") || !input.value) return;
  event.preventDefault();
  input.value = "";
  input.dispatchEvent(new Event("input", {bubbles: true}));
});

document.addEventListener("focusout", function(event) {
  if (event.target.id === "r-filter-sources") filterResearchList("sources");
  if (event.target.id === "r-filter-dossiers") filterResearchList("dossiers");
});

document.addEventListener("click", function(event) {
  var showMore = event.target.closest("[data-research-show-more]");
  if (showMore) {
    var moreKind = showMore.dataset.researchShowMore;
    if (researchWindowState[moreKind]) {
      researchWindowState[moreKind].limit += moreKind === "dossiers" ? RESEARCH_DOSSIER_PAGE_SIZE : RESEARCH_LIST_PAGE_SIZE;
      if (moreKind === "sources" || moreKind === "dossiers") filterResearchList(moreKind);
      else if (moreKind === "claims") renderResearchClaimCards();
      else if (moreKind === "decisions") renderResearchDecisionCards();
    }
    return;
  }
  var cloudTag = event.target.closest("[data-cloud-tag]");
  if (cloudTag) {
    var cloudKind = cloudTag.dataset.cloudKind;
    var cloudInput = document.getElementById("r-filter-" + cloudKind);
    if (cloudInput) {
      var tagVal = cloudTag.dataset.cloudTag;
      cloudInput.value = cloudInput.value.trim().toLowerCase() === tagVal.toLowerCase() ? "" : tagVal;
      if (researchWindowState[cloudKind]) {
        researchWindowState[cloudKind].limit = cloudKind === "dossiers" ? RESEARCH_DOSSIER_PAGE_SIZE : RESEARCH_LIST_PAGE_SIZE;
      }
      filterResearchList(cloudKind);
    }
    return;
  }
  var filterTag = event.target.closest("[data-filter-tag]");
  if (filterTag) {
    var list = filterTag.closest("#research-sources-list, #research-dossiers-list");
    var kind = list && list.id === "research-dossiers-list" ? "dossiers" : "sources";
    var input = document.getElementById("r-filter-" + kind);
    if (input) {
      input.value = filterTag.dataset.filterTag;
      if (researchWindowState[kind]) {
        researchWindowState[kind].limit = kind === "dossiers" ? RESEARCH_DOSSIER_PAGE_SIZE : RESEARCH_LIST_PAGE_SIZE;
      }
      filterResearchList(kind);
    }
    return;
  }
  var zoteroTag = event.target.closest("[data-zotero-tag]");
  if (zoteroTag) {
    var query = document.getElementById("r-zotero-query");
    var browse = document.getElementById("r-zotero-browse");
    if (query && browse) {
      query.value = zoteroTag.dataset.zoteroTag;
      browse.click();
    }
  }
});

// Coalesce ordinary in-flight reads only; post-write refreshes supersede older reads.
var researchListRefreshes = {};
function researchListRead(kind, overview, changedId, freshRead) {
  var state = researchListRefreshes[kind];
  // An earlier root/project observation cannot own this context's first read.
  if (!state || !acceptResearchContext(state.context, {})) {
    state = researchListRefreshes[kind] = {sequence: 0, pending: null, context: researchReadContext()};
  }
  if (overview && Array.isArray(overview[kind])) {
    // Startup's shared overview must not replace a newer tab/post-write request.
    return Promise.resolve(state.sequence && !freshRead ? null : {state: state, sequence: ++state.sequence, data: overview});
  }
  if (state.pending && !changedId && !freshRead) return state.pending;
  var sequence = ++state.sequence;
  var pending = researchApiGet("research/" + kind).then(function(data) {
    return {state: state, sequence: sequence, data: data};
  });
  state.pending = pending;
  pending.then(function() {
    if (state.pending === pending) state.pending = null;
  });
  return pending;
}

function acceptResearchList(kind, reading) {
  var state = researchListRefreshes[kind];
  return Boolean(state && reading && reading.state === state && reading.sequence === state.sequence);
}

async function refreshResearchSources(overview, changedId, freshRead) {
  var sourceListProject = researchSelectionProjectId;
  clearResearchSourceSelections();
  var listHost = document.getElementById("research-sources-list");
  if (!listHost) return;
  if (!listHost.children.length) LixityResearchCards.render(listHost, {loading: true});
  var reading = await researchListRead("sources", overview, changedId, freshRead);
  if (!acceptResearchList("sources", reading)) return;
  var data = reading.data;
  if (sourceListProject !== researchSelectionProjectId && data.project_id &&
      data.project_id !== researchSelectionProjectId) return;
  if (data.ok && data.project_id && data.project_id !== researchSelectionProjectId) {
    clearResearchSourceSelections(); discardResearchEvidenceDraft();
    researchPassageContexts = Object.create(null);
    researchSelectionProjectId = data.project_id;
    ++researchProjectStatusRead;
  }
  if (!data.ok || !Array.isArray(data.sources)) {
    researchWindowState.sources.items = [];
    renderResearchTagCloud("sources", []);
    renderWindowedResearchList("sources", listHost, [], data.message || uiLabel("research_load_sources_failed"));
    filterResearchList("sources");
    return;
  }
  var sources = data.sources;
  reading.state.count = sources.length;
  var external = sources.find(function(s) { return s.context && s.context.external_reference; });
  var libraryInput = document.getElementById("r-zotero-library");
  if (external && libraryInput && !zoteroSelection) libraryInput.value = external.context.external_reference.library;
  if (!sources.length) {
    researchWindowState.sources.items = [];
    renderResearchTagCloud("sources", []);
    renderWindowedResearchList("sources", listHost, [], uiLabel("research_no_sources"));
    filterResearchList("sources");
    return;
  }
  researchWindowState.sources.items = sources.map(function(s) {
    var external = s.context && s.context.external_reference;
    var mediaOrPassages = ["image/png", "image/jpeg", "video/mp4", "video/webm"].includes(s.media_type)
      ? s.media_type
      : uiCountFormat("research_passages_count", s.passages);
    var sizeKb = Math.round((s.byte_length || 0) / 1024) + " KB";
    return {
      key: JSON.stringify(s),
      id: s.id,
      title: s.title,
      metaRight: [{
        text: mediaOrPassages + " · " + sizeKb,
        title: uiLabel("research_tab_sources_help")
      }],
      tags: s.tags || [],
      tagsInteractive: true,
      zotero: external ? {library: external.library, key: external.item_key} : null,
      details: "source",
      filterText: [s.title, s.id].concat(s.tags || []).join(" ").toLowerCase(),
    };
  });
  renderResearchTagCloud("sources", sources);
  if (researchWindowState.sources.items.length <= (researchWindowState.sources.limit || RESEARCH_LIST_PAGE_SIZE)) {
    renderWindowedResearchList("sources", listHost, researchWindowState.sources.items, null);
  }
  filterResearchList("sources");
}

var researchDossiersPayload = null, researchDossiersContext = null;
function renderResearchDossiersView(data) {
  var listHost = document.getElementById("research-dossiers-list");
  if (!listHost || !data) return;
  var dossiers = data.dossiers || [];
  var collections = data.collections || data.dossier_collections || [];
  var unassignedIds = data.unassigned_dossier_ids || [];
  var bar = document.getElementById("r-dos-collection-bar");
  var colSelect = document.getElementById("r-dos-collection-select");
  var colNote = document.getElementById("r-dos-collection-note");
  var selectedCol = colSelect ? (colSelect.value || "all") : "all";
  if (bar && colSelect) {
    bar.hidden = !collections.length;
    colSelect.innerHTML = '<option value="all">' + escapeHtml(uiLabel("research_dossier_collection_all")) + '</option>' +
      collections.map(function(col) {
        return '<option value="' + escapeHtml(col.id) + '">' + escapeHtml(col.name) + ' (' + (col.available_count || 0) + ')</option>';
      }).join("") +
      '<option value="unassigned">' + escapeHtml(uiLabel("research_dossier_collection_unassigned")) + ' (' + unassignedIds.length + ')</option>';
    if (selectedCol !== "all" && selectedCol !== "unassigned" && !collections.some(function(c) { return c.id === selectedCol; })) {
      selectedCol = "all";
    }
    colSelect.value = selectedCol;
    Array.from(colSelect.options).forEach(function(option) { option.defaultSelected = option.value === selectedCol; });
  }
  var byId = Object.fromEntries(dossiers.map(function(d) { return [d.id, d]; }));
  var activeCollection = collections.find(function(c) { return c.id === selectedCol; }) || null;
  var visibleDossiers = dossiers;
  if (activeCollection) {
    visibleDossiers = (activeCollection.entries || []).filter(function(entry) { return entry.status === "available"; }).map(function(entry) { return byId[entry.dossier_id]; }).filter(Boolean);
  } else if (selectedCol === "unassigned") {
    var unassignedSet = new Set(unassignedIds);
    visibleDossiers = dossiers.filter(function(d) { return unassignedSet.has(d.id); });
  }
  if (bar && typeof renderCollectionFileCheck === "function" && !window.LixitySite.readOnly) renderCollectionFileCheck(bar, activeCollection);
  if (colNote) {
    var unavailableCount = activeCollection ? (activeCollection.unavailable_count || 0) : 0;
    colNote.hidden = !unavailableCount;
    colNote.textContent = unavailableCount ? uiCountFormat("research_dossier_collection_unavailable", unavailableCount) : "";
  }
  if (!dossiers.length) {
    researchWindowState.dossiers = {items: [], limit: RESEARCH_DOSSIER_PAGE_SIZE};
    renderResearchTagCloud("dossiers", []);
    renderWindowedResearchList("dossiers", listHost, [], uiLabel("research_no_dossiers"));
    filterResearchList("dossiers");
    return;
  }
  renderResearchTagCloud("dossiers", visibleDossiers);
  if (!visibleDossiers.length) {
    researchWindowState.dossiers = {items: [], limit: RESEARCH_DOSSIER_PAGE_SIZE};
    renderWindowedResearchList("dossiers", listHost, [], uiLabel("research_dossier_collection_empty"));
    filterResearchList("dossiers");
    return;
  }
  researchWindowState.dossiers.items = visibleDossiers.map(function(d) {
    var badges = d.review_needed
      ? [{label: uiLabel("research_review_needed"), cls: "badge-warning ml-2", title: uiLabel("research_review_needed_hint")}]
      : [];
    var metaRight = [{
      text: uiCountFormat("research_evidence_count", d.evidence_count),
      title: uiLabel("research_dossier_evidence_help")
    }];
    if (d.origin === "manual" || d.origin === "lixity-manuscript") metaRight.unshift({text: researchDossierOriginLabel(d.origin)});
    if (d.revision) {
      metaRight.push({
        text: uiFormat("research_revision_number", { revision: d.revision }),
        title: uiLabel("research_dossier_revision_help")
      });
    }
    if (Array.isArray(d.collections) && d.collections.length) {
      metaRight.push({
        text: d.collections.map(function(m) { return m.name + " #" + m.position; }).join(", "),
        title: uiLabel("research_dossier_collection_membership_help")
      });
    }
    return {
      key: JSON.stringify(d),
      id: d.id,
      title: d.title,
      compact: true,
      badges: badges,
      metaRight: metaRight,
      excerpt: d.excerpt,
      sections: d.sections || [],
      tags: d.tags || [],
      tagsInteractive: true,
      details: "dossier",
      reader: Boolean(document.getElementById("workspace-reader")),
      revision: "dossier",
      filterText: [d.title, d.id, d.excerpt].concat(d.tags || [], d.sections || []).join(" ").toLowerCase(),
    };
  });
  researchWindowState.dossiers.limit = RESEARCH_DOSSIER_PAGE_SIZE;
  if (researchWindowState.dossiers.items.length <= RESEARCH_DOSSIER_PAGE_SIZE) {
    renderWindowedResearchList("dossiers", listHost, researchWindowState.dossiers.items, null);
  }
  filterResearchList("dossiers");
}

function topResearchTags(items) {
  var counts = Object.create(null);
  (items || []).forEach(function(item) {
    (item.tags || []).forEach(function(raw) {
      var tag = String(raw || "").trim();
      if (tag) counts[tag] = (counts[tag] || 0) + 1;
    });
  });
  return Object.keys(counts).sort(function(a, b) {
    return counts[b] - counts[a] || a.localeCompare(b);
  }).slice(0, 12);
}

async function refreshResearchDossiers(overview, changedId, freshRead) {
  var context = researchReadContext();
  var listHost = document.getElementById("research-dossiers-list");
  if (!listHost) return;
  if (!listHost.children.length) LixityResearchCards.render(listHost, {loading: true});
  var reading = await researchListRead("dossiers", overview, changedId, freshRead);
  if (!acceptResearchList("dossiers", reading) || !acceptResearchContext(context, reading.data)) return;
  var data = reading.data;
  if (!data.ok || !Array.isArray(data.dossiers)) {
    researchWindowState.dossiers = {items: [], limit: RESEARCH_DOSSIER_PAGE_SIZE};
    renderWindowedResearchList("dossiers", listHost, [], data.message || uiLabel("research_load_dossiers_failed"));
    return;
  }
  var dossiers = data.dossiers.map(function(dossier) {
    return Object.assign({}, dossier, {tags: researchDossierDisplayTags(dossier.tags)});
  });
  reading.state.count = dossiers.length;
  researchDossiersPayload = Object.assign({}, data, {dossiers: dossiers});
  researchDossiersContext = context;
  ["r-claim-dossier-select", "r-decision-dossier-select"].forEach(function(selectId) {
    var dossierSelect = document.getElementById(selectId);
    if (!dossierSelect) return;
    var selectedDossier = dossierSelect.value;
    dossierSelect.innerHTML = '<option value="">' + escapeHtml(uiLabel("research_no_dossier")) + '</option>' + dossiers.map(function(d) {
      return '<option value="' + escapeHtml(d.id) + '">' + escapeHtml(d.title) + '</option>';
    }).join("");
    if (dossiers.some(function(d) { return d.id === selectedDossier; })) dossierSelect.value = selectedDossier;
  });
  if (window.LixityComponents) {
    var dosTags = topResearchTags(dossiers);
    window.LixityComponents.renderTagSuggestions("r-dos-tag-suggestions", dosTags, uiLabel("research_tag_suggestions"));
    window.LixityComponents.renderTagSuggestions("r-ingest-tag-suggestions", dosTags, uiLabel("research_tag_suggestions"));
    window.LixityComponents.syncEmptySelect("r-dos-eids");
  }
  syncAllSearchableSelects();
  if (typeof refreshResearchCollectionEditor === "function") refreshResearchCollectionEditor(researchDossiersPayload);
  renderResearchDossiersView(researchDossiersPayload);
  return data;
}

document.addEventListener("change", async function(event) {
  if (event.target.id === "r-dos-collection-select" && researchDossiersPayload) {
    var context = researchReadContext();
    var collections = researchDossiersPayload.collections || researchDossiersPayload.dossier_collections || [];
    var chosen = collections.find(function(c) { return c.id === event.target.value; });
    if (chosen && typeof selectResearchCollectionEditor === "function") await selectResearchCollectionEditor(event.target, chosen);
    if (event.target.isConnected && acceptResearchContext(context, {})) {
      renderResearchDossiersView(researchDossiersPayload);
      window.LixityResearchDrafts?.syncDesktopDirty();
    }
  }
});

function researchClaimChoiceLabel(claim) {
  function label(item) {
    return researchRecordLabel(item, "claim") + (item.scope && item.scope.time_period ? " · " + item.scope.time_period : "") +
      " · " + uiFormat("research_revision_number", {revision: item.revision});
  }
  var text = label(claim);
  // Names, dates and versions can all match. Keep the remaining choices
  // explicitly distinguishable without requiring anyone to type an ID.
  var matches = Object.values(researchClaimChoices).filter(function(other) { return label(other) === text; });
  var index = matches.findIndex(function(other) { return other.id === claim.id; });
  return text + (matches.length > 1 && index >= 0 ? " · " + uiFormat("research_choice_number", {number: index + 1}) : "");
}

function updateResearchRelationControls() {
  var save = document.getElementById("r-relation-save");
  if (!save) return;
  var from = document.getElementById("r-relation-from").value;
  var to = document.getElementById("r-relation-to").value;
  save.disabled = researchRelationPending || !researchContextToken() || !researchClaimsSnapshot ||
    !researchClaimChoices[from] || !researchClaimChoices[to] || from === to;
  var type = document.getElementById("r-relation-type");
  if (type) {
    var schema = Number(type.form.dataset.archiveSchema || 0);
    document.getElementById("r-relation-compatibility").hidden = type.value !== "causes" || schema >= 6;
    document.getElementById("r-story-link-compatibility").hidden = type.value !== "precedes" || schema >= 10;
  }
}

function researchTimelineScale(entry) {
  var period = entry.period;
  if (!period) return "";
  function part(iso) {
    if (period.precision === "year") return iso.slice(0, 4);
    if (period.precision === "month") return iso.slice(5, 7) + "/" + iso.slice(0, 4);
    return iso;
  }
  var start = part(period.start), end = part(period.end);
  return start === end ? start : start + " – " + end;
}

function researchTimelineAnchor(claimId) {
  return "research-timeline-" + String(claimId).replace(/[^A-Za-z0-9]+/g, "-");
}

function researchTimelineStrip(rows) {
  if (!rows.length) return "";
  function day(iso) { return Date.parse(iso + "T00:00:00Z") / 86400000; }
  var earliest = rows.reduce(function(best, entry) { return entry.period.start < best ? entry.period.start : best; }, rows[0].period.start);
  var latest = rows.reduce(function(best, entry) { return entry.period.end > best ? entry.period.end : best; }, rows[0].period.end);
  var low = day(earliest), high = day(latest), span = Math.max(high - low, 1);
  var body = rows.map(function(entry) {
    var start = day(entry.period.start), end = day(entry.period.end);
    var left = (start - low) / span * 100;
    var width = Math.max((end - start) / span * 100, 0.8);
    return '<li><a class="research-timeline-strip-row" href="#' + researchTimelineAnchor(entry.claim_id) + '">' +
      '<span class="research-timeline-strip-label"><span class="research-timeline-strip-badge">' +
      escapeHtml(researchTimelineScale(entry)) + '</span>' + escapeHtml(entry.title) + '</span>' +
      '<span class="research-timeline-strip-track"><span class="research-timeline-strip-bar" style="left:' +
      left.toFixed(3) + '%;width:' + width.toFixed(3) + '%"></span></span></a></li>';
  }).join("");
  var summaryText = uiCountFormat("research_timeline_span", rows.length, {start: earliest.slice(0, 4), end: latest.slice(0, 4)});
  var listBlock = '<ol>' + body + '</ol>' +
    '<p class="ctl-note">' + escapeHtml(uiLabel("research_timeline_strip_hint")) + '</p>';
  if (rows.length > 12) {
    return '<div class="research-timeline-strip"><details class="research-details" id="r-timeline-strip-details">' +
      '<summary>' + escapeHtml(uiLabel("research_timeline_strip_heading")) + ' · ' + escapeHtml(summaryText) + '</summary>' +
      listBlock + '</details></div>';
  }
  return '<div class="research-timeline-strip"><h4>' + escapeHtml(uiLabel("research_timeline_strip_heading")) + '</h4>' +
    '<p class="ctl-note">' + escapeHtml(summaryText) + '</p>' + listBlock + '</div>';
}

function researchTimelineEntry(entry, compactMode) {
  var scale = researchTimelineScale(entry);
  var scope = [entry.place, (entry.actors || []).join(", ")].filter(Boolean).join(" · ");
  var authored = entry.time_period ? uiLabel("research_scope_time") + " " + entry.time_period : "";
  var position = Number.isInteger(entry.start_line) ? uiCountFormat(
    "research_dossier_character_lines", entry.end_line - entry.start_line + 1,
    {start: entry.start_line, end: entry.end_line}
  ) : "";
  var details = [entry.chapter_title, position, authored, scope].filter(Boolean).join(" · ");
  var fullText = String(entry.statement || "");
  var longStatement = Boolean(compactMode) && fullText.length > 180;
  var shortText = longStatement ? (fullText.slice(0, 180).trim() + "…") : fullText;
  return '<li id="' + researchTimelineAnchor(entry.link_id || entry.claim_id) + '" data-claim-id="' + escapeHtml(entry.claim_id) +
    '"><article class="research-card">' +
    (scale ? '<p class="research-timeline-scale"><span>' + escapeHtml(scale) + '</span></p>' : '') +
    '<h4>' + escapeHtml(entry.title) + '</h4>' +
    (details ? '<p class="ctl-note">' + escapeHtml(details) + '</p>' : '') +
    '<p class="research-timeline-statement"' +
      (longStatement ? ' data-full-statement="' + escapeHtml(fullText) + '" data-short-statement="' + escapeHtml(shortText) + '"' : '') +
      '>' + escapeHtml(shortText) + '</p>' +
    (longStatement ? '<button type="button" class="ctl ctl-sm" data-timeline-expand aria-expanded="false">' + escapeHtml(uiLabel("research_timeline_read_more")) + '</button>' : '') +
    '<p class="ctl-note">' + escapeHtml(uiLabel("research_confidence_" + entry.confidence)) + ' · ' +
      escapeHtml(uiFormat("research_revision_number", {revision: entry.revision})) + '</p>' +
    (entry.reason ? '<p class="research-timeline-reason">' + escapeHtml(uiLabel("research_timeline_" + entry.reason)) + '</p>' : '') +
    researchRevisionActions("claim", entry.claim_id) + '</article></li>';
}

function researchTimelineEraKey(entry) {
  var endYear = Number(String((entry.period && (entry.period.end || entry.period.start)) || "").slice(0, 4));
  var startYear = Number(String((entry.period && entry.period.start) || "").slice(0, 4));
  var y = Number.isFinite(startYear) && startYear > 0 ? startYear : endYear;
  if (!Number.isFinite(y) || y <= 0) return "other";
  if (y <= 1945) return "pre1945";
  if (y <= 1999) return "1946_1999";
  if (y <= 2024) return "2000_2024";
  return "2025_plus";
}

function researchTimelineRenderInteractive(timelineHost, datedRows, unplacedRows) {
  var eraLabels = {
    all: uiLabel("research_filter_all"),
    pre1945: "≤ 1945",
    "1946_1999": "1946–1999",
    "2000_2024": "2000–2024",
    "2025_plus": "2025+",
  };
  var counts = {all: datedRows.length, pre1945: 0, "1946_1999": 0, "2000_2024": 0, "2025_plus": 0};
  datedRows.forEach(function(r) {
    var k = researchTimelineEraKey(r);
    if (counts[k] !== undefined) counts[k] += 1;
  });
  var activeEra = "all";
  var filterText = "";
  var pageSize = 10;
  var limit = pageSize;
  var compactCards = datedRows.length > 6;

  function filteredDated() {
    var q = filterText.trim().toLowerCase();
    return datedRows.filter(function(r) {
      if (activeEra !== "all" && researchTimelineEraKey(r) !== activeEra) return false;
      if (!q) return true;
      var hay = [r.title, r.statement, r.place, r.time_period].concat(r.actors || []).join(" ").toLowerCase();
      return hay.indexOf(q) !== -1;
    });
  }

  function paint(preserveInput) {
    var visible = filteredDated();
    var capped = visible.slice(0, limit);
    var remaining = visible.length - capped.length;
    var eraOrder = ["all", "pre1945", "1946_1999", "2000_2024", "2025_plus"].filter(function(k) {
      return k === "all" || counts[k] > 0;
    });
    var controlsHtml = datedRows.length > 6 ? (
      '<div class="research-timeline-controls">' +
        '<input type="search" class="ctl" id="r-timeline-filter" value="' + escapeHtml(filterText) + '" placeholder="' +
          escapeHtml(uiLabel("research_filter_placeholder")) + '" aria-label="' +
          escapeHtml(uiLabel("research_filter_placeholder")) + '"/>' +
        '<div class="chip-row" role="group" aria-label="' + escapeHtml(uiLabel("research_timeline_eras")) + '">' +
          eraOrder.map(function(k) {
            var pressed = activeEra === k;
            return '<button type="button" class="ctl ctl-sm" data-timeline-era="' + k + '" aria-pressed="' + pressed + '">' +
              escapeHtml(eraLabels[k]) + ' (' + counts[k] + ')</button>';
          }).join("") +
        '</div>' +
      '</div>'
    ) : "";

    var bodyHtml =
      '<p class="ctl-note">' + escapeHtml(uiLabel("research_timeline_hint")) + '</p>' +
      '<p class="ctl-note">' + escapeHtml(uiLabel("research_timeline_examples")) +
        ' <code>1912 · 1912-03 · 1912-05-01 · 1912–1914</code></p>' +
      controlsHtml +
      researchTimelineStrip(visible) +
      '<h3>' + escapeHtml(uiLabel("research_timeline_dated")) + ' (' + visible.length + ')</h3>' +
      (capped.length ? '<ol class="research-timeline research-timeline-dated">' +
        capped.map(function(r) { return researchTimelineEntry(r, compactCards); }).join("") + '</ol>' +
        (remaining > 0 ? '<p class="mt-2"><button type="button" class="ctl ctl-sm" id="r-timeline-more">' +
          escapeHtml(uiLabel("research_show_more") + " (+" + remaining + ")") + '</button></p>' : '') :
        '<p class="ctl-note">' + escapeHtml(uiLabel("research_timeline_no_dated")) + '</p>') +
      '<h3>' + escapeHtml(uiLabel("research_timeline_unplaced")) + ' (' + unplacedRows.length + ')</h3>' +
      (unplacedRows.length ? '<p class="ctl-note">' + escapeHtml(uiLabel("research_timeline_placement_hint")) + '</p>' +
        '<ol class="research-timeline research-timeline-unplaced">' +
        unplacedRows.map(function(r) { return researchTimelineEntry(r, compactCards); }).join("") + '</ol>' :
        '<p class="ctl-note">' + escapeHtml(uiLabel("research_timeline_no_unplaced")) + '</p>');

    var prevQuery = preserveInput ? document.getElementById("r-timeline-filter") : null;
    var selStart = prevQuery ? prevQuery.selectionStart : null;
    timelineHost.innerHTML = bodyHtml;
    var input = document.getElementById("r-timeline-filter");
    if (input) {
      if (preserveInput) {
        input.focus({preventScroll: true});
        if (selStart !== null && typeof input.setSelectionRange === "function") {
          input.setSelectionRange(selStart, selStart);
        }
      }
      input.addEventListener("input", function() {
        filterText = input.value || "";
        limit = pageSize;
        paint(true);
      });
    }
    timelineHost.querySelectorAll("[data-timeline-era]").forEach(function(btn) {
      btn.addEventListener("click", function() {
        activeEra = btn.dataset.timelineEra || "all";
        limit = pageSize;
        paint(false);
      });
    });
    var moreBtn = document.getElementById("r-timeline-more");
    if (moreBtn) {
      moreBtn.addEventListener("click", function() {
        limit += pageSize;
        paint(false);
      });
    }
    timelineHost.querySelectorAll("[data-timeline-expand]").forEach(function(btn) {
      btn.addEventListener("click", function() {
        var stmt = btn.previousElementSibling;
        if (!stmt) return;
        var expanded = btn.getAttribute("aria-expanded") === "true";
        stmt.textContent = expanded ? (stmt.dataset.shortStatement || "") : (stmt.dataset.fullStatement || "");
        btn.setAttribute("aria-expanded", String(!expanded));
        btn.textContent = uiLabel(expanded ? "research_timeline_read_more" : "research_timeline_read_less");
      });
    });
    timelineHost.querySelectorAll(".research-timeline-strip-row").forEach(function(link) {
      link.addEventListener("click", function(event) {
        var href = link.getAttribute("href") || "";
        if (!href.startsWith("#")) return;
        var targetId = href.slice(1);
        if (!document.getElementById(targetId)) {
          limit = visible.length;
          paint(false);
          var target = document.getElementById(targetId);
          if (target) {
            event.preventDefault();
            scrollAndFlash(target);
          }
        }
      });
    });
  }
  paint(false);
}

function researchRelationEndpoint(endpoint) {
  return escapeHtml(endpoint.title || "") + (endpoint.time_period ? " · " + escapeHtml(endpoint.time_period) : "") +
    ' · ' + escapeHtml(uiFormat("research_revision_number", {revision: endpoint.revision})) +
    ' · ' + escapeHtml(uiLabel("research_confidence_" + endpoint.confidence));
}

function researchRelationCard(relation) {
  var predicate = relation.relation === "precedes" ? "research_relation_precedes" : "research_relation_causes";
  return '<article class="research-card research-relation-card" data-relation-id="' + escapeHtml(relation.relation_id) + '">' +
    '<p class="research-relation-endpoints"><span>' + researchRelationEndpoint(relation.from_claim) + '</span><strong>' +
    escapeHtml(uiLabel(predicate)) + '</strong><span>' + researchRelationEndpoint(relation.to_claim) + '</span></p>' +
    '<p class="ctl-note">' + escapeHtml(uiLabel("research_relation_" + relation.state)) + '</p>' +
    (relation.rationale ? '<p class="research-timeline-statement">' + escapeHtml(relation.rationale) + '</p>' : '') +
    (relation.review_needed ? '<p class="ctl-status err">' + escapeHtml(uiLabel("research_relation_review")) + '</p>' : '') +
    researchRevisionActions("claim_relation", relation.relation_id) + '</article>';
}

function renderResearchRelativeTimeline(host, timeline) {
  function heading(key) {
    return '<h3>' + escapeHtml(uiLabel(key)) + '</h3>';
  }
  function note(key) {
    return '<p class="ctl-note">' + escapeHtml(uiLabel(key)) + '</p>';
  }
  function rows(entries, ordered) {
    var list = ordered ? "ol" : "ul";
    return '<' + list + ' class="research-timeline">' + entries.map(function(entry) {
      return researchTimelineEntry(entry, false);
    }).join("") + '</' + list + '>';
  }
  var unplaced = timeline.unplaced || [];
  var content;
  var unplacedHeading;
  if (timeline.mode === "story") {
    var groups = timeline.groups || [];
    var review = timeline.review_needed || [];
    content = groups.map(function(group) {
      var links = "";
      if (group.state !== "ordered") {
        var claims = new Map(group.entries.map(function(entry) { return [entry.claim_id, entry]; }));
        links = '<ul class="research-timeline">' + group.relations.map(function(relation) {
          return '<li>' + researchRelationEndpoint(claims.get(relation.from_claim_id)) + ' ' +
            '<strong>' + escapeHtml(uiLabel("research_relation_precedes")) + '</strong> ' +
            researchRelationEndpoint(claims.get(relation.to_claim_id)) + '</li>';
        }).join("") + '</ul>';
      }
      return heading("research_timeline_story_" + group.state) + links + rows(group.entries, group.state === "ordered");
    }).join("") || note("research_timeline_story_empty");
    if (review.length) content += heading("research_timeline_story_review") + review.map(researchRelationCard).join("");
    unplacedHeading = "research_timeline_story_unplaced";
  } else {
    var entries = timeline.entries || [];
    content = entries.length ? rows(entries, true) : note("research_timeline_reading_empty");
    if (timeline.source_state !== "available") content = note("research_timeline_source_unavailable");
    unplacedHeading = "research_timeline_reading_unplaced";
  }
  host.innerHTML = content + (unplaced.length ? heading(unplacedHeading) + rows(unplaced, false) : "");
}

async function refreshResearchClaimProjections() {
  var request = ++researchProjectionRead;
  var activeResearchTab = document.querySelector('.research-tabs [data-rtab].active');
  if (!activeResearchTab || (activeResearchTab.dataset.rtab !== "claims" && activeResearchTab.dataset.rtab !== "timeline")) return;
  var context = researchReadContext();
  var timelineHost = document.getElementById("research-claims-timeline");
  var relationsHost = document.getElementById("research-claim-relations");
  if (!timelineHost || !relationsHost) return;
  var mode = document.getElementById("r-timeline-mode");
  var timelineMode = mode && !window.LixitySite.readOnly ? mode.value : "calendar";
  var toolContext = timelineMode === "reading" && window.LixityResearchTools && window.LixityResearchTools.context();
  var addStoryLink = document.getElementById("r-add-story-link");
  if (addStoryLink) addStoryLink.hidden = timelineMode !== "story" || !researchContextToken();
  ["from", "to"].forEach(function(role) {
    var select = document.getElementById("r-relation-" + role), previous = select.value;
    select.innerHTML = '<option value="">' + escapeHtml(uiLabel("research_select_claim")) + '</option>' +
      Object.values(researchClaimChoices).map(function(claim) {
        return '<option value="' + escapeHtml(claim.id) + '">' + escapeHtml(researchClaimChoiceLabel(claim)) + '</option>';
      }).join("");
    if (researchClaimChoices[previous]) select.value = previous;
  });
  syncAllSearchableSelects();
  updateResearchRelationControls();
  var include = document.getElementById("r-relation-retracted").checked;
  var timelineEndpoint = "research/timeline" + (timelineMode === "calendar" ? "" : "?mode=" + timelineMode);
  var responses = await Promise.all([researchApiGet(timelineEndpoint),
    researchApiGet("research/claim-relations?include_retracted=" + include)]);
  if (request !== researchProjectionRead || !responses.every(function(data) {return acceptResearchContext(context, data);}) ||
      (toolContext && toolContext !== window.LixityResearchTools.context())) return;
  var timeline = responses[0], relations = responses[1];
  var datedRows = timeline.dated || [], unplacedRows = timeline.unplaced || [];
  if (timeline.ok && timelineMode === "calendar") {
    researchTimelineRenderInteractive(timelineHost, datedRows, unplacedRows);
  } else if (timeline.ok) {
    renderResearchRelativeTimeline(timelineHost, timeline);
  } else {
    timelineHost.innerHTML = '<p class="ctl-note">' + escapeHtml(timeline.message || uiLabel("research_load_claims_failed")) + '</p>';
  }
  var callout = document.getElementById("r-timeline-callout");
  if (callout) {
    callout.hidden = !timeline.ok || timelineMode !== "calendar";
    if (!callout.hidden) callout.textContent = uiFormat("research_timeline_callout", {
      dated: datedRows.length, total: datedRows.length + unplacedRows.length});
  }
  if (!relations.ok) {
    relationsHost.textContent = relations.message || uiLabel("research_load_claims_failed");
    return;
  }
  document.getElementById("r-relation-form").dataset.archiveSchema = String(relations.archive_schema_version || "").split("/").pop();
  updateResearchRelationControls();
  if (!researchContextToken()) document.getElementById("r-relation-status").textContent = uiLabel("research_relation_unavailable");
  relationsHost.innerHTML = (relations.relations || []).map(researchRelationCard).join("") ||
    '<p class="ctl-note">' + escapeHtml(uiLabel("research_relation_empty")) + '</p>';
}

document.addEventListener("change", function(event) {
  if (["r-relation-from", "r-relation-to", "r-relation-type"].includes(event.target.id)) updateResearchRelationControls();
  if (event.target.id === "r-relation-retracted") refreshResearchClaimProjections();
  if (event.target.id === "r-timeline-mode") {
    document.getElementById("research-claims-timeline").textContent = uiLabel("research_loading");
    refreshResearchClaimProjections();
  }
});
document.addEventListener("click", function(event) {
  if (event.target.id === "r-add-story-link") {
    document.getElementById("research-tab-claims").click();
    document.getElementById("r-relation-composer").open = true;
    var relationType = document.getElementById("r-relation-type");
    relationType.value = "precedes";
    updateResearchRelationControls();
    relationType.focus();
    return;
  }
  if (event.target.id === "r-find-passage") {
    if (!researchEvidenceDraft) researchEvidenceReview = reviewedEvidenceClaim();
    document.getElementById("r-search-scope").value = "sources";
    if (window.LixityResearchTools) window.LixityResearchTools.open("search", event.target);
    else document.querySelector('[data-rtab="search"]').click();
    document.getElementById("r-search-query").focus();
  }
});
var researchRelationForm = document.getElementById("r-relation-form");
if (researchRelationForm) researchRelationForm.addEventListener("submit", async function(event) {
  event.preventDefault();
  if (researchRelationPending) return;
  var from = document.getElementById("r-relation-from"), to = document.getElementById("r-relation-to");
  var type = document.getElementById("r-relation-type");
  var rationale = document.getElementById("r-relation-rationale"), reading = document.getElementById("r-relation-status");
  var fromClaim = researchClaimChoices[from.value], toClaim = researchClaimChoices[to.value];
  if (!fromClaim || !toClaim || from.value === to.value || !researchContextToken() || !researchClaimsSnapshot) {
    reading.textContent = uiLabel("research_relation_required"); return;
  }
  var context = researchReadContext(), submitted = {from: from.value, to: to.value, relation: type.value, rationale: rationale.value};
  researchRelationPending = true; updateResearchRelationControls();
  document.getElementById("r-relation-save").setAttribute("aria-busy", "true");
  try {
    var result = await researchApiPost("research-claim-relation", {project_id: context.projectId,
      expected_snapshot: researchClaimsSnapshot, from_claim_id: from.value, to_claim_id: to.value,
      from_claim_revision: fromClaim.revision, to_claim_revision: toClaim.revision,
      relation: submitted.relation, rationale: submitted.rationale.trim() || null});
    if (!acceptResearchContext(context, result)) return;
    reading.textContent = result.ok ? uiLabel("research_relation_saved") : result.message || uiLabel("research_relation_unavailable");
    if (result.ok) {
      if (from.value === submitted.from && to.value === submitted.to &&
          type.value === submitted.relation && rationale.value === submitted.rationale) {
        from.value = ""; to.value = ""; rationale.value = "";
      }
      await refreshResearchClaims();
    }
  } finally {
    researchRelationPending = false; updateResearchRelationControls();
    document.getElementById("r-relation-save").removeAttribute("aria-busy");
  }
});

var researchClaimCardItems = [];
var researchDecisionsRender = 0;

function renderResearchFilterPills(hostId, attrName, options, activeValue, onSelect) {
  var host = document.getElementById(hostId);
  if (!host) return;
  if (!options || !options.length) {
    host.hidden = true;
    host.replaceChildren();
    return;
  }
  var frag = document.createDocumentFragment();
  options.forEach(function(opt) {
    var btn = document.createElement("button");
    btn.type = "button";
    var isActive = opt.value === activeValue;
    btn.className = "ctl ctl-sm" + (isActive ? " active" : "");
    btn.setAttribute(attrName, opt.value);
    btn.setAttribute("aria-pressed", String(isActive));
    btn.textContent = opt.label + " (" + opt.count + ")";
    btn.addEventListener("click", function() { onSelect(opt.value); });
    frag.appendChild(btn);
  });
  host.replaceChildren(frag);
  host.hidden = false;
}

function renderResearchClaimFilterPills() {
  var items = researchClaimCardItems;
  if (!items.length) {
    renderResearchFilterPills("r-claims-filter-pills", "data-claim-filter", [], "all", function() {});
    return;
  }
  var counts = {evidenced: 0, disputed: 0, hypothetical: 0};
  items.forEach(function(item) {
    var conf = item.confidence === "evidenced" || item.confidence === "disputed" ? item.confidence : "hypothetical";
    counts[conf] += 1;
  });
  var options = [
    {value: "all", label: uiLabel("research_filter_all"), count: items.length},
    {value: "evidenced", label: uiLabel("research_confidence_evidenced"), count: counts.evidenced},
    {value: "disputed", label: uiLabel("research_confidence_disputed"), count: counts.disputed},
    {value: "hypothetical", label: uiLabel("research_confidence_hypothetical"), count: counts.hypothetical}
  ];
  renderResearchFilterPills("r-claims-filter-pills", "data-claim-filter", options, researchWindowState.claims.filter, function(val) {
    researchWindowState.claims.filter = val;
    researchWindowState.claims.limit = RESEARCH_LIST_PAGE_SIZE;
    renderResearchClaimFilterPills();
    renderResearchClaimCards();
  });
}

function renderResearchClaimCards() {
  var host = document.getElementById("research-claims-list");
  if (!host) return;
  if (!researchClaimCardItems.length) {
    renderWindowedResearchList("claims", host, [], uiLabel("research_no_claims"));
    return;
  }
  var activeFilter = researchWindowState.claims.filter || "all";
  var filtered = activeFilter === "all"
    ? researchClaimCardItems
    : researchClaimCardItems.filter(function(item) { return item.confidence === activeFilter; });
  renderWindowedResearchList("claims", host, filtered, filtered.length ? null : uiLabel("research_no_claims"));
}

async function refreshResearchClaims(overview) {
  var request = ++researchClaimsRead;
  var context = researchReadContext();
  var listHost = document.getElementById("research-claims-list");
  var selectHost = document.getElementById("r-decision-claim-select");
  var linkClaimSelect = document.getElementById("r-link-claim-select");
  if (!listHost) return;
  if (!listHost.children.length) LixityResearchCards.render(listHost, {loading: true});
  // Startup's overview has no archive snapshot. Evidence actions need the
  // versioned catalogue before their result can survive an unchanged refresh.
  var versionedOverview = overview && Array.isArray(overview.claims) &&
    typeof overview.snapshot === "string" && overview.snapshot;
  var data = versionedOverview ? overview : await researchApiGet("research/claims");
  if (request !== researchClaimsRead || !acceptResearchContext(context, data)) return;
  if (!data.ok) {
    researchClaimCardItems = [];
    renderResearchClaimFilterPills();
    renderWindowedResearchList("claims", listHost, [], data.message || uiLabel("research_load_claims_failed"));
    return;
  }
  var claims = data.claims || [];
  if (window.LixityComponents) {
    window.LixityComponents.renderTagSuggestions("r-claim-tag-suggestions", topResearchTags(claims), uiLabel("research_tag_suggestions"));
  }
  researchClaimsSnapshot = typeof data.snapshot === "string" && data.snapshot || null;
  researchClaimChoices = Object.fromEntries(claims.map(function(claim) {return [claim.id, claim];}));
  refreshResearchClaimProjections();
  if (selectHost) {
    var selectedDecisionClaim = selectHost.value;
    selectHost.innerHTML = '<option value="">' + escapeHtml(uiLabel("research_no_claim_linked")) + '</option>' +
      claims.map(function(c) {
        return '<option value="' + escapeHtml(c.id) + '">' + escapeHtml(researchClaimChoiceLabel(c)) + '</option>';
      }).join("");
    if (claims.some(function(c) { return c.id === selectedDecisionClaim; })) selectHost.value = selectedDecisionClaim;
  }
  if (linkClaimSelect) {
    var selectedEvidenceClaim = linkClaimSelect.value;
    linkClaimSelect.innerHTML = '<option value="">' + escapeHtml(uiLabel("research_select_claim")) + '</option>' +
      claims.map(function(c) {
        return '<option value="' + escapeHtml(c.id) + '">' + escapeHtml(researchClaimChoiceLabel(c)) + '</option>';
      }).join("");
    if (claims.some(function(c) { return c.id === selectedEvidenceClaim; })) linkClaimSelect.value = selectedEvidenceClaim;
  }
  syncAllSearchableSelects();
  if (!claims.length) {
    researchClaimCardItems = [];
    renderResearchClaimFilterPills();
    renderWindowedResearchList("claims", listHost, [], uiLabel("research_no_claims"));
    return;
  }
  var catalogueContext = researchClaimsSnapshot ? JSON.stringify([context.projectId, context.token, researchClaimsSnapshot]) : null;
  var previousItems = new Map(researchClaimCardItems.map(function(item) {return [item.id, item];}));
  researchClaimCardItems = claims.map(function(c) {
    var key = JSON.stringify(c), previous = previousItems.get(c.id);
    // Evidence/source changes can leave the claim bytes unchanged. Reuse its
    // pending or loaded panel only for the same accepted archive and context.
    if (catalogueContext && previous && previous.key === key && previous.catalogueContext === catalogueContext) return previous;
    var confKey = c.confidence === "evidenced" ? "evidenced" : (c.confidence === "disputed" ? "disputed" : "hypothetical");
    var confClass = confKey === "evidenced" ? "badge-success" : (confKey === "disputed" ? "badge-warning" : "badge-neutral");
    var confLabel = confKey === "evidenced" ? uiLabel("research_confidence_evidenced")
      : (confKey === "disputed" ? uiLabel("research_confidence_disputed") : uiLabel("research_confidence_hypothetical"));
    var scopeParts = [];
    if (c.scope) {
      if (c.scope.time_period) scopeParts.push(uiLabel("research_scope_time") + " " + c.scope.time_period);
      if (c.scope.place) scopeParts.push(uiLabel("research_scope_place") + " " + c.scope.place);
      if (c.scope.actors && c.scope.actors.length) scopeParts.push(uiLabel("research_scope_actors") + " " + c.scope.actors.join(", "));
    }
    var metaRight = [];
    if (c.revision) {
      metaRight.push({
        text: uiFormat("research_revision_number", { revision: c.revision }),
        title: "Revisionsstand und Fassungsnummer dieser These"
      });
    }
    var dossierLine = null;
    if (c.dossier_id) {
      dossierLine = uiLabel("research_dossier") + ": " + researchReferenceLabel("dossier", {id:c.dossier_id, revision:c.dossier_revision});
    }
    return {
      key: key,
      catalogueContext: catalogueContext,
      id: c.id,
      confidence: confKey,
      title: c.title,
      badges: [{label: confLabel, cls: confClass}],
      metaRight: metaRight,
      statementHtml: renderSafeMarkdown(c.statement),
      scopeText: scopeParts.join(" · "),
      dossierLine: dossierLine,
      tags: c.tags || [],
      evidence: true,
      revision: "claim",
    };
  });
  renderResearchClaimFilterPills();
  renderResearchClaimCards();
}

function renderResearchDecisionFilterPills() {
  var items = researchWindowState.decisions.items;
  if (!items.length) {
    renderResearchFilterPills("r-decisions-filter-pills", "data-decision-filter", [], "all", function() {});
    return;
  }
  var devCount = 0, noDevCount = 0;
  items.forEach(function(item) {
    if (item.deviation) devCount += 1;
    else noDevCount += 1;
  });
  var options = [
    {value: "all", label: uiLabel("research_filter_all"), count: items.length},
    {value: "deviation", label: uiLabel("research_deliberate_deviation"), count: devCount},
    {value: "no_deviation", label: uiLabel("research_no_deviation_recorded"), count: noDevCount}
  ];
  renderResearchFilterPills("r-decisions-filter-pills", "data-decision-filter", options, researchWindowState.decisions.filter, function(val) {
    researchWindowState.decisions.filter = val;
    researchWindowState.decisions.limit = RESEARCH_LIST_PAGE_SIZE;
    renderResearchDecisionFilterPills();
    renderResearchDecisionCards();
  });
}

function renderResearchDecisionCards() {
  var host = document.getElementById("research-decisions-list");
  if (!host) return;
  var items = researchWindowState.decisions.items;
  if (!items.length) {
    renderWindowedResearchList("decisions", host, [], uiLabel("research_no_decisions"));
    return;
  }
  var activeFilter = researchWindowState.decisions.filter || "all";
  var filtered = activeFilter === "all"
    ? items
    : items.filter(function(item) { return activeFilter === "deviation" ? item.deviation : !item.deviation; });
  renderWindowedResearchList("decisions", host, filtered, filtered.length ? null : uiLabel("research_no_decisions"));
}

async function refreshResearchDecisions(overview) {
  var listHost = document.getElementById("research-decisions-list");
  if (!listHost) return;
  if (!listHost.children.length) LixityResearchCards.render(listHost, {loading: true});
  var data = overview && Array.isArray(overview.decisions) ? overview : await researchApiGet("research/decisions");
  if (!data.ok) {
    researchWindowState.decisions.items = [];
    renderResearchDecisionFilterPills();
    renderWindowedResearchList("decisions", listHost, [], data.message || uiLabel("research_load_decisions_failed"));
    return;
  }
  var decisions = data.decisions || [];
  if (!decisions.length) {
    researchWindowState.decisions.items = [];
    renderResearchDecisionFilterPills();
    renderWindowedResearchList("decisions", listHost, [], uiLabel("research_no_decisions"));
    return;
  }
  // The previous string renderer replaced the whole list, so a refresh closed
  // any open decision impact panel and dropped its loaded content. Keep that:
  // the impact view can hold stale acknowledgement state. Sources and dossiers
  // keep their open details via identity keys.
  var decisionsRender = ++researchDecisionsRender;
  researchWindowState.decisions.items = decisions.map(function(d) {
    var badges = [d.deviation_from_fact
      ? {label: uiLabel("research_deliberate_deviation"), cls: "badge-warning"}
      : {label: uiLabel("research_no_deviation_recorded"), cls: "badge-neutral"}];
    var metaRight = [];
    if (d.revision) {
      metaRight.push({
        text: uiFormat("research_revision_number", { revision: d.revision }),
        title: "Revisionsstand und Fassungsnummer dieser Entscheidung"
      });
    }
    var claimLine = null;
    if (d.claim_id) {
      claimLine = uiLabel("research_decision_claim") + " " + researchReferenceLabel("claim", {id:d.claim_id, revision:d.claim_revision});
    }
    return {
      key: "decision:" + decisionsRender + ":" + d.id,
      id: d.id,
      deviation: Boolean(d.deviation_from_fact),
      title: d.title,
      badges: badges,
      metaRight: metaRight,
      rationaleHtml: renderSafeMarkdown(d.rationale),
      impactHtml: d.impact_on_plot ? renderSafeMarkdown(d.impact_on_plot) : null,
      impactLabel: uiLabel("research_decision_impact"),
      relatedLine: claimLine,
      decisionImpact: true,
      revision: "decision",
    };
  });
  renderResearchDecisionFilterPills();
  renderResearchDecisionCards();
}

var SEARCHABLE_SELECT_IDS = [
  "r-dos-eids",
  "r-claim-dossier-select",
  "r-decision-claim-select",
  "r-decision-dossier-select",
  "r-link-claim-select",
  "r-relation-from",
  "r-relation-to"
];

function filterSelectOptions(select, rawQuery) {
  var query = String(rawQuery || "").trim().toLowerCase();
  Array.from(select.options).forEach(function(opt) {
    var keep = opt.value === "" || opt.selected || !query || opt.textContent.toLowerCase().includes(query);
    opt.hidden = !keep;
    opt.disabled = !keep;
  });
}

function renderSelectChips(select) {
  var chipsHost = document.getElementById(select.id + "-chips");
  if (!chipsHost) return;
  var selected = Array.from(select.options).filter(function(opt) { return opt.selected && opt.value !== ""; });
  if (!selected.length) {
    chipsHost.hidden = true;
    chipsHost.replaceChildren();
    return;
  }
  var frag = document.createDocumentFragment();
  selected.forEach(function(opt) {
    var chip = document.createElement("button");
    chip.type = "button";
    chip.className = "research-tag";
    chip.dataset.selectChipSelect = select.id;
    chip.dataset.selectChipValue = opt.value;
    chip.textContent = opt.textContent + " ×";
    frag.appendChild(chip);
  });
  chipsHost.replaceChildren(frag);
  chipsHost.hidden = false;
}

function syncSearchableSelect(select) {
  if (!select || !select.id) return;
  var searchInput = document.getElementById(select.id + "-search");
  if (!searchInput) return;
  var isMultiEids = select.id === "r-dos-eids";
  var shouldShowSearch = !select.hidden && (isMultiEids ? select.options.length > 0 : select.options.length > 10);
  searchInput.hidden = !shouldShowSearch;
  if (!shouldShowSearch && searchInput.value) searchInput.value = "";
  filterSelectOptions(select, searchInput.value);
  renderSelectChips(select);
}

function ensureSearchableSelect(selectId) {
  var select = document.getElementById(selectId);
  if (!select || select.dataset.searchableMounted === "1") return select;
  select.dataset.searchableMounted = "1";
  var search = document.createElement("input");
  search.type = "search";
  search.className = "ctl ctl-sm mb-1";
  search.id = select.id + "-search";
  search.placeholder = uiLabel("research_filter_select");
  search.setAttribute("aria-label", search.placeholder);
  search.dataset.selectSearchFor = select.id;
  search.hidden = true;
  search.addEventListener("input", function() {
    filterSelectOptions(select, search.value);
  });
  var chips = document.createElement("div");
  chips.className = "research-tags mt-1";
  chips.id = select.id + "-chips";
  chips.dataset.selectChipsFor = select.id;
  chips.hidden = true;
  select.parentNode.insertBefore(search, select);
  select.parentNode.insertBefore(chips, select.nextSibling);
  select.addEventListener("change", function() {
    filterSelectOptions(select, search.value);
    renderSelectChips(select);
  });
  if (typeof MutationObserver === "function") {
    var syncing = false;
    new MutationObserver(function() {
      if (syncing) return;
      syncing = true;
      try { syncSearchableSelect(select); }
      finally { syncing = false; }
    }).observe(select, {childList: true, attributes: true, attributeFilter: ["hidden"]});
  }
  syncSearchableSelect(select);
  return select;
}

function syncAllSearchableSelects() {
  SEARCHABLE_SELECT_IDS.forEach(function(id) {
    var select = ensureSearchableSelect(id);
    if (select) syncSearchableSelect(select);
  });
}

document.addEventListener("click", function(event) {
  var chip = event.target.closest("[data-select-chip-select]");
  if (!chip) return;
  var select = document.getElementById(chip.dataset.selectChipSelect);
  if (!select) return;
  var val = chip.dataset.selectChipValue;
  if (select.multiple) {
    Array.from(select.options).forEach(function(opt) {
      if (opt.value === val) opt.selected = false;
    });
  } else {
    select.value = "";
  }
  select.dispatchEvent(new Event("change", {bubbles: true}));
  syncSearchableSelect(select);
});

syncAllSearchableSelects();

// Research workspace: editorial review and decision acknowledgements.
// Split of the former research.js; _JS_FILES concatenates the parts in
// the original order, so load-time behaviour is unchanged.
function researchEditorialFlags(flags, decisionAfterDossier) {
  var after = decisionAfterDossier === undefined ? (flags || []).includes("decision_after_dossier") : decisionAfterDossier;
  return '<ul class="research-editorial-flags" data-decision-after-dossier="' + (after ? '1' : '0') + '">' + (flags || []).map(function(flag) {
    return '<li data-editorial-flag="' + escapeHtml(flag) + '">' + escapeHtml(uiLabel("research_editorial_" + flag)) + '</li>';
  }).join("") + '</ul>';
}

function acknowledgeEditorialFlags(pair, status) {
  var card = pair.closest(".research-card");
  var flags = card && card.querySelector(".research-editorial-flags");
  if (!flags) return;
  var names = Array.from(flags.querySelectorAll("[data-editorial-flag]")).map(function(item) {
    return item.dataset.editorialFlag;
  }).filter(function(name) {
    return !["decision_after_dossier", "author_review_needed", "stale_author_acknowledgement"].includes(name);
  });
  var after = flags.dataset.decisionAfterDossier === "1";
  if (status === "review_needed") {
    if (after) names.push("decision_after_dossier");
    names.push("author_review_needed");
  }
  var replacement = document.createElement("div");
  replacement.innerHTML = researchEditorialFlags(names, after);
  flags.replaceWith(replacement.firstElementChild);
}

function researchEditorialTime(timestamp) {
  return '<time datetime="' + escapeHtml(timestamp) + '">' +
    escapeHtml(new Date(timestamp).toLocaleString(document.documentElement.lang || "en", {timeZone: "UTC"})) + ' UTC</time>';
}

function researchDecisionAcknowledgement(context) {
  if (!context.dossierId || !context.snapshot || !Number.isInteger(context.decisionRevision) ||
      !Number.isInteger(context.dossierRevision)) return "";
  var ack = context.acknowledgement;
  var applied = Boolean(ack && ack.current === true && ack.status === "applied");
  var status = ack ? uiLabel(ack.current === true ?
    (applied ? "research_decision_applied" : "research_decision_review_needed") :
    "research_decision_earlier_assessment") : "";
  if (window.LixitySite.readOnly) return status ? '<p class="ctl-note">' + escapeHtml(status) + '</p>' : '';
  var blocked = (context.flags || []).includes("withdrawn_dossier");
  return '<div class="research-decision-acknowledgement" data-decision-ack-dossier="' + escapeHtml(context.dossierId) +
    '" data-decision-ack-decision="' + escapeHtml(context.decisionId) +
    '" data-decision-ack-decision-revision="' + context.decisionRevision +
    '" data-decision-ack-dossier-revision="' + context.dossierRevision +
    '" data-decision-ack-snapshot="' + escapeHtml(context.snapshot) +
    '" data-decision-ack-project="' + escapeHtml(researchSelectionProjectId) +
    '" data-decision-ack-token="' + escapeHtml(researchContextToken()) + '">' +
    (status ? '<p class="ctl-note">' + escapeHtml(status) + '</p>' : '') +
    '<p class="ctl-note">' + escapeHtml(uiLabel("research_decision_ack_help")) + '</p>' +
    '<button type="button" class="ctl" data-decision-ack-status="' + (applied ? 'review_needed' : 'applied') + '"' +
    (blocked ? ' disabled' : '') + '>' + escapeHtml(uiLabel(applied ? "research_decision_reopen_review" : "research_decision_mark_applied")) + '</button>' +
    '<p class="ctl-status" data-decision-ack-feedback role="alert" aria-live="assertive" hidden></p></div>';
}

function researchDecisionComparison(context) {
  if (!context.dossierId || !context.snapshot || !Number.isInteger(context.decisionRevision) ||
      !Number.isInteger(context.dossierRevision) || (context.flags || []).includes("withdrawn_dossier")) return "";
  var ack = context.acknowledgement || {};
  return '<details class="research-decision-review" data-decision-review' +
    ' data-review-decision="' + escapeHtml(context.decisionId) + '" data-review-dossier="' + escapeHtml(context.dossierId) +
    '" data-review-decision-revision="' + context.decisionRevision + '" data-review-dossier-revision="' + context.dossierRevision +
    '" data-review-snapshot="' + escapeHtml(context.snapshot) + '" data-review-project="' + escapeHtml(researchSelectionProjectId) +
    '" data-review-token="' + escapeHtml(researchContextToken()) + '" data-review-ack-decision="' + (ack.decision_revision || "") +
    '" data-review-ack-dossier="' + (ack.dossier_revision || "") + '">' +
    '<summary>' + escapeHtml(uiLabel("research_decision_compare")) + '</summary>' +
    '<div data-decision-review-body aria-live="polite"></div>' +
    '<button type="button" class="ctl ctl-compact" data-decision-review-close>' +
    escapeHtml(uiLabel("research_decision_review_close")) + '</button></details>';
}

function researchDecisionComparisonContext(disclosure) {
  return {projectId: disclosure.dataset.reviewProject || null, token: disclosure.dataset.reviewToken};
}

function researchDecisionComparisonAssessment(disclosure) {
  var decision = Number(disclosure.dataset.reviewAckDecision), dossier = Number(disclosure.dataset.reviewAckDossier);
  return decision && dossier ? uiFormat("research_decision_review_assessment", {decision: decision, dossier: dossier}) :
    uiLabel("research_decision_review_no_assessment");
}

function researchDecisionComparisonError(disclosure, message) {
  var body = disclosure.querySelector("[data-decision-review-body]");
  disclosure._decisionReviewLoaded = false;
  body.removeAttribute("aria-busy");
  body.innerHTML = '<p class="ctl-status err" role="status">' + escapeHtml(message) + '</p>' +
    '<button type="button" class="ctl ctl-compact" data-decision-review-retry>' +
    escapeHtml(uiLabel("research_decision_review_retry")) + '</button>';
}

function researchDecisionComparisonHistory(kind, id, revision) {
  return '<button type="button" class="ctl ctl-compact" data-research-history="' + kind + '" data-record-id="' +
    escapeHtml(id) + '" data-record-revision="' + revision + '">' + escapeHtml(uiFormat("research_revision_number", {revision: revision})) + '</button>';
}

async function loadResearchDecisionComparison(disclosure) {
  if (!disclosure.open) return;
  var context = researchDecisionComparisonContext(disclosure);
  if (!acceptResearchContext(context, {})) {
    researchDecisionComparisonError(disclosure, uiLabel("research_decision_ack_conflict"));
    return;
  }
  if (disclosure._decisionReviewLoaded || disclosure._decisionReviewPending) return;
  var request = disclosure._decisionReviewRequest = (disclosure._decisionReviewRequest || 0) + 1;
  var snapshot = disclosure.dataset.reviewSnapshot;
  var specs = [{kind: "decision", id: disclosure.dataset.reviewDecision, revision: Number(disclosure.dataset.reviewDecisionRevision)},
    {kind: "dossier", id: disclosure.dataset.reviewDossier, revision: Number(disclosure.dataset.reviewDossierRevision)}];
  var acknowledgedRevision = Number(disclosure.dataset.reviewAckDossier);
  if (acknowledgedRevision && acknowledgedRevision !== specs[1].revision)
    specs.push({kind: "dossier", id: specs[1].id, revision: acknowledgedRevision});
  var body = disclosure.querySelector("[data-decision-review-body]");
  disclosure._decisionReviewPending = true;
  body.textContent = uiLabel("research_revision_loading");
  body.setAttribute("aria-busy", "true");
  var records = await Promise.all(specs.map(function(spec) {
    return researchApiGet("research/record?kind=" + spec.kind + "&id=" + encodeURIComponent(spec.id) + "&revision=" + spec.revision);
  }));
  if (request !== disclosure._decisionReviewRequest || !disclosure.isConnected || !disclosure.open) return;
  disclosure._decisionReviewPending = false;
  if (snapshot !== disclosure.dataset.reviewSnapshot || !acceptResearchContext(context, {})) {
    researchDecisionComparisonError(disclosure, uiLabel("research_decision_ack_conflict"));
    return;
  }
  var invalid = records.findIndex(function(data, index) {
    var spec = specs[index], record = data.record;
    return !data.ok || data.schema_version !== "research-record-local/1" || !acceptResearchContext(context, data) ||
      data.project_id !== context.projectId || data.snapshot !== snapshot || data.kind !== spec.kind ||
      data.record_id !== spec.id || !record || record.kind !== spec.kind || record.id !== spec.id || record.project_id !== context.projectId ||
      record.revision !== spec.revision || typeof record.title !== "string" ||
      (spec.kind === "decision" ? typeof record.rationale !== "string" ||
        (record.impact_on_plot !== null && typeof record.impact_on_plot !== "string") :
        typeof record.body !== "string") || data.latest_revision !== (spec.kind === "decision" ? specs[0].revision : specs[1].revision);
  });
  if (invalid !== -1) {
    var failed = records[invalid];
    researchDecisionComparisonError(disclosure, failed.ok ? uiLabel("research_decision_ack_conflict") :
      uiFormat("research_decision_review_failed", {reason: failed.message || uiLabel("research_status_unavailable")}));
    return;
  }
  var decision = records[0].record, dossier = records[1].record;
  body.removeAttribute("aria-busy");
  body.innerHTML = '<p class="ctl-note">' + escapeHtml(uiLabel("research_decision_review_scope")) + '</p>' +
    '<p class="ctl-note" data-decision-review-assessment>' + escapeHtml(researchDecisionComparisonAssessment(disclosure)) + '</p>' +
    '<div class="research-decision-review-grid"><section data-decision-review-latest="decision">' +
    '<h4>' + escapeHtml(uiFormat("research_decision_review_latest_decision", {revision: decision.revision})) + '</h4>' +
    '<p class="research-decision-review-title">' + escapeHtml(decision.title) + '</p>' +
    '<div class="research-prose markdown-body">' + renderSafeMarkdown(decision.rationale) + '</div>' +
    (decision.impact_on_plot ? '<p class="ctl-note">' + escapeHtml(uiLabel("research_decision_plot")) + '</p>' +
      '<div class="research-prose markdown-body">' + renderSafeMarkdown(decision.impact_on_plot) + '</div>' : '') +
    (decision.deviation_from_fact ? '<p class="ctl-note">' + escapeHtml(uiLabel("research_deviation_checkbox")) + '</p>' : '') +
    researchDecisionComparisonHistory("decision", decision.id, decision.revision) +
    '</section><section data-decision-review-latest="dossier"><h4>' +
    escapeHtml(uiFormat("research_decision_review_latest_dossier", {revision: dossier.revision})) + '</h4>' +
    '<p class="research-decision-review-title">' + escapeHtml(dossier.title) + '</p>' +
    researchDossierBodyHtml(dossier.body, records[1]) + researchDecisionComparisonHistory("dossier", dossier.id, dossier.revision) +
    (records[2] ? '<details class="research-decision-review-earlier" data-decision-review-earlier open><summary>' +
      escapeHtml(uiFormat("research_decision_review_earlier_dossier", {revision: acknowledgedRevision})) + '</summary>' +
      '<p class="research-decision-review-title">' + escapeHtml(records[2].record.title) + '</p>' +
      researchDossierBodyHtml(records[2].record.body, records[2]) +
      researchDecisionComparisonHistory("dossier", dossier.id, acknowledgedRevision) + '</details>' : '') + '</section></div>';
  disclosure._decisionReviewLoaded = true;
}

function updateResearchDecisionComparison(comparison, snapshot, decisionRevision, dossierRevision) {
  comparison.dataset.reviewSnapshot = snapshot;
  comparison.dataset.reviewAckDecision = decisionRevision;
  comparison.dataset.reviewAckDossier = dossierRevision;
  var assessment = comparison.querySelector("[data-decision-review-assessment]");
  if (assessment) assessment.textContent = researchDecisionComparisonAssessment(comparison);
  var earlier = comparison.querySelector("[data-decision-review-earlier]");
  if (earlier && comparison.dataset.reviewAckDossier === comparison.dataset.reviewDossierRevision) earlier.remove();
  if (comparison._decisionReviewPending) {
    ++comparison._decisionReviewRequest;
    comparison._decisionReviewPending = false;
    researchDecisionComparisonError(comparison, uiLabel("research_decision_ack_conflict"));
  }
}

function advanceResearchDecisionComparisons(payload, acknowledged) {
  document.querySelectorAll("[data-decision-review]").forEach(function(comparison) {
    if (comparison.dataset.reviewSnapshot !== payload.expected_snapshot ||
        !acceptResearchContext(researchDecisionComparisonContext(comparison), acknowledged)) return;
    var matching = comparison.dataset.reviewDecision === payload.decision_id && comparison.dataset.reviewDossier === payload.dossier_id &&
      Number(comparison.dataset.reviewDecisionRevision) === payload.expected_decision_revision &&
      Number(comparison.dataset.reviewDossierRevision) === payload.expected_dossier_revision;
    updateResearchDecisionComparison(comparison, acknowledged.snapshot,
      matching ? String(payload.expected_decision_revision) : comparison.dataset.reviewAckDecision,
      matching ? String(payload.expected_dossier_revision) : comparison.dataset.reviewAckDossier);
  });
}

function renderDossierSectionsDisclosure(sections) {
  if (!sections || !sections.length) return "";
  return '<details class="research-sections-disclosure"><summary class="research-tag research-tag-more">' +
    escapeHtml(uiLabel("research_sections")) + ' (' + sections.length + ')</summary>' +
    '<p class="ctl-note">' + sections.map(escapeHtml).join(" · ") + '</p></details>';
}

function researchAffectedDossier(dossier, impact) {
  return '<div class="research-card"><strong>' + escapeHtml(dossier.title) + '</strong>' +
    '<p class="ctl-note">' + escapeHtml(uiFormat("research_decision_dossier_versions", {
      pinned: dossier.pinned_revisions.join(", "), current: dossier.current_revision
    })) + '</p><p class="ctl-note">' + escapeHtml(uiLabel("research_editorial_dossier_date")) + ': ' +
    researchEditorialTime(dossier.created_at) + '</p>' + researchEditorialFlags(dossier.flags, dossier.decision_after_dossier) +
    renderDossierSectionsDisclosure(dossier.sections) +
    (!dossier.withdrawn ? researchDetailsControl("dossier", dossier.id) : '') +
    researchDecisionComparison({decisionId: impact.decision.id, decisionRevision: impact.decision.revision,
      dossierId: dossier.id, dossierRevision: dossier.current_revision, snapshot: impact.snapshot,
      acknowledgement: dossier.acknowledgement, flags: dossier.flags}) +
    researchDecisionAcknowledgement({decisionId: impact.decision.id, decisionRevision: impact.decision.revision,
      dossierId: dossier.id, dossierRevision: dossier.current_revision, snapshot: impact.snapshot,
      acknowledgement: dossier.acknowledgement, flags: dossier.flags}) + '</div>';
}

var researchReviewRequest = 0;
var researchAcknowledgementPending = false;
async function refreshResearchEditorialReview(options) {
  var host = document.getElementById("research-editorial-review");
  if (!host) return;
  var preserve = Boolean(options);
  var request = ++researchReviewRequest;
  var context = researchReadContext();
  if (!preserve) host.textContent = uiLabel("research_loading");
  var report = await researchApiGet("research/review");
  if (request !== researchReviewRequest || !acceptResearchContext(context, report)) return;
  if (preserve && report.ok && report.snapshot !== options.expectedSnapshot) {
    researchStatus(uiLabel("research_decision_ack_conflict"), false);
    return;
  }
  if (preserve && !report.ok) {
    researchStatus(report.message || uiLabel("research_status_unavailable"), false);
    return;
  }
  if (!report.ok) {
    host.textContent = report.message || uiLabel("research_status_unavailable");
    return;
  }
  if (report.schema_version !== "research-editorial-review-local/1" || !Array.isArray(report.candidates)) {
    host.textContent = report.message || uiLabel("research_status_unavailable");
    return;
  }
  if (!report.candidates.length) {
    host.textContent = uiLabel("research_editorial_empty");
    return;
  }
  var outlines = report.dossier_outlines || {};
  var rendered = '<p class="ctl-note">' + escapeHtml(uiCountFormat("research_editorial_count", report.candidate_count)) + '</p>' +
    report.candidates.map(function(candidate) {
      var sections = (candidate.sections && candidate.sections.length)
        ? candidate.sections
        : ((candidate.dossier_id && outlines[candidate.dossier_id]) || []);
      var expanded = Boolean(typeof reviewFilter !== "undefined" && reviewFilter) || report.candidates.length <= 2;
      var summary = '<summary><span class="research-review-candidate-title">' + escapeHtml(candidate.title) + '</span>' +
        (candidate.dossier_title ? '<span class="ctl-note research-review-candidate-dossier">' + escapeHtml(candidate.dossier_title) + '</span>' : '') +
        '<span class="research-badge badge-warning">' + escapeHtml(uiLabel("research_review_needed")) + '</span></summary>';
      var body = (candidate.dossier_title ? '<p>' + escapeHtml(candidate.dossier_title) + '</p>' : '') +
        '<p class="ctl-note">' + escapeHtml(uiFormat("research_revision_number", {revision: candidate.decision_revision})) + ' · ' +
        escapeHtml(uiLabel("research_editorial_decision_date")) + ': ' + researchEditorialTime(candidate.decision_created_at) + '</p>' +
        (candidate.dossier_created_at ? '<p class="ctl-note">' + escapeHtml(uiLabel("research_editorial_dossier_date")) + ': ' +
          researchEditorialTime(candidate.dossier_created_at) + '</p>' : '') +
        researchEditorialFlags(candidate.flags, candidate.decision_created_at > candidate.dossier_created_at) +
        (candidate.dossier_id ? '<p class="ctl-note">' + escapeHtml(uiFormat("research_decision_dossier_versions", {
          pinned: candidate.pinned_revisions.join(", "), current: candidate.current_revision
        })) + '</p>' : '') +
        renderDossierSectionsDisclosure(sections) +
        (candidate.dossier_id && !candidate.flags.includes("withdrawn_dossier") ? researchDetailsControl("dossier", candidate.dossier_id) : '') +
        researchRevisionActions("decision", candidate.decision_id) +
        researchDecisionComparison({decisionId: candidate.decision_id, decisionRevision: candidate.decision_revision,
          dossierId: candidate.dossier_id, dossierRevision: candidate.current_revision, snapshot: report.snapshot,
          acknowledgement: candidate.acknowledgement, flags: candidate.flags}) +
        researchDecisionAcknowledgement({decisionId: candidate.decision_id, decisionRevision: candidate.decision_revision,
          dossierId: candidate.dossier_id, dossierRevision: candidate.current_revision, snapshot: report.snapshot,
          acknowledgement: candidate.acknowledgement, flags: candidate.flags});
      return '<details class="research-card research-review-candidate" data-review-candidate-decision="' +
        escapeHtml(candidate.decision_id) + '" data-review-candidate-dossier="' + escapeHtml(candidate.dossier_id || "") + '"' +
        (expanded ? ' open' : '') + '>' + summary + '<div class="research-review-candidate-body">' + body + '</div></details>';
    }).join("");
  if (!preserve) { host.innerHTML = rendered; return; }
  var focused = document.activeElement;
  var fresh = document.createElement("div");
  fresh.innerHTML = rendered;
  var retained = new Map();
  host.querySelectorAll(".research-card").forEach(function(card) {
    var pair = card.querySelector(".research-decision-acknowledgement");
    if (pair) retained.set(pair.dataset.decisionAckDecision + ":" + pair.dataset.decisionAckDossier, card);
  });
  fresh.querySelectorAll(".research-card").forEach(function(card) {
    var pair = card.querySelector(".research-decision-acknowledgement");
    var previous = pair && retained.get(pair.dataset.decisionAckDecision + ":" + pair.dataset.decisionAckDossier);
    if (!previous) return;
    var previousPair = previous.querySelector(".research-decision-acknowledgement");
    if (previousPair.dataset.decisionAckDecisionRevision !== pair.dataset.decisionAckDecisionRevision ||
        previousPair.dataset.decisionAckDossierRevision !== pair.dataset.decisionAckDossierRevision ||
        previousPair.dataset.decisionAckProject !== pair.dataset.decisionAckProject ||
        previousPair.dataset.decisionAckToken !== pair.dataset.decisionAckToken) return;
    previous.querySelector(".research-editorial-flags").replaceWith(card.querySelector(".research-editorial-flags"));
    if (previousPair.contains(focused)) focused = pair.querySelector("[data-decision-ack-status]");
    previousPair.replaceWith(pair);
    card.replaceWith(previous);
  });
  host.replaceChildren.apply(host, Array.from(fresh.childNodes));
  if (focused && focused.isConnected && document.activeElement !== focused) focused.focus({preventScroll: true});
}


// Research workspace: project info, initialization and delegated interactions.
// Split of the former research.js; _JS_FILES concatenates the parts in
// the original order, so load-time behaviour is unchanged.
function researchClaimAssessment(confidence, counts, includeLabel) {
  var parts = [(includeLabel === false ? "" : uiLabel("research_confidence_field") + ": ") + uiLabel("research_confidence_" + confidence)];
  if (counts) ["supports", "contextualizes", "contradicts", "qualifies"].forEach(function (role) {
    if (role === "supports" || counts[role]) parts.push(uiLabel("research_relation_" + role) + ": " + counts[role]);
  });
  return parts.join(" · ");
}

function ocrReading(ocr) {
  ocr = ocr || {};
    var ocrStatus = ocr.status === "ready (probed)" ? "ready" : ocr.status;
    var badgeClass = ocrStatus === "ready" ? "ok" : (ocrStatus === "native_only" ? "note" : "err");
    var ocrLabels = {
      ready: ocr.backend === "tesseract" ? ["research_ocr_tesseract_ready", "research_ocr_tesseract_ready_help"] : ["research_ocr_ready", "research_ocr_ready_help"],
      native_only: ["research_ocr_native", "research_ocr_native_help"],
      partial: ["research_ocr_partial", "research_ocr_partial_help"],
      misconfigured_worker: ["research_ocr_worker_error", "research_ocr_worker_error_help"],
      misconfigured_backend: ["research_ocr_tesseract_error", "research_ocr_tesseract_error_help"],
      missing_dependencies: ["research_ocr_missing", "research_ocr_missing_help"]
    };
    var ocrKeys = Object.prototype.hasOwnProperty.call(ocrLabels, ocrStatus)
      ? ocrLabels[ocrStatus] : ["research_ocr_unknown", "research_ocr_unknown_help"];
    var labelText = uiLabel(ocrKeys[0]);
    var guidanceText = uiLabel(ocrKeys[1]);
    if (ocr.requested_languages && ocr.requested_languages.length) {
      guidanceText += " " + uiFormat("research_ocr_languages", {languages: ocr.requested_languages.join(" + ")});
    }
    if (ocr.missing_languages && ocr.missing_languages.length) {
      guidanceText += " " + uiFormat("research_ocr_missing_languages", {languages: ocr.missing_languages.join(" + ")});
    }
  return {label: labelText, guidance: guidanceText, badge: badgeClass};
}

var researchProjectInfoPending = null;

function refreshResearchProjectInfo(freshRead) {
  var pending = readResearchProjectInfo(freshRead);
  researchProjectInfoPending = pending;
  return pending.finally(function() {
    if (researchProjectInfoPending === pending) researchProjectInfoPending = null;
  });
}

async function readResearchProjectInfo(freshRead) {
  var statusRead = ++researchProjectStatusRead;
  var activeRootEl = document.getElementById("r-active-root");
  if (activeRootEl && (!activeRootEl.textContent || activeRootEl.textContent.trim() === "")) {
    activeRootEl.className = "ctl-status loading";
    activeRootEl.textContent = uiLabel("research_loading");
  }
  var status = await researchApiGet("research/status", undefined, freshRead === false);
  if (statusRead !== researchProjectStatusRead) return {ok: false, superseded: true};
  if (status.ok === true && researchSelectionProjectId !== (status.project_id || null)) {
    ++researchSearchRead; ++researchClaimsRead; ++researchProjectionRead;
    researchClaimsSnapshot = null; researchClaimChoices = Object.create(null);
    clearResearchSourceSelections(); discardResearchEvidenceDraft();
    researchPassageContexts = Object.create(null);
    researchDossiersPayload = null;
    if (typeof resetManuscriptDossierDrafts === "function") resetManuscriptDossierDrafts();
    researchSelectionProjectId = status.project_id || null;
    if (window.LixityResearchTools) window.LixityResearchTools.reset();
  }
  if (zoteroProjectId !== (status.project_id || null)) {
    clearZoteroSelection();
    zoteroProjectId = status.project_id || null;
  }
  if (activeRootEl && status && status.ok && (status.project_root || status.project_title)) {
    var rootPath = String(status.project_root || status.project_title);
    var rootName = rootPath.split(/[\\/]/).filter(Boolean).pop() || rootPath;
    activeRootEl.className = "ctl-note";
    activeRootEl.title = rootPath;
    activeRootEl.textContent = uiLabel("research_project") + " " + rootName;
    if (status.initialized) {
      var counts = Object.entries({sources: status.sources_count, dossiers: status.dossiers_count,
        claims: status.claims_count, decisions: status.decisions_count});
      if (counts.every(function([, count]) { return Number.isSafeInteger(count) && count >= 0; })) {
        var number = new Intl.NumberFormat(document.documentElement.lang || undefined);
        var summary = {root: rootName};
        counts.forEach(function([kind, count]) {
          summary[kind] = uiCountFormat("research_project_count_" + kind, count, {count: number.format(count)});
        });
        activeRootEl.textContent = uiFormat("research_project_summary", summary);
      } else {
        activeRootEl.textContent += " · " + uiLabel("research_project_counts_unavailable");
      }
    }
  } else if (activeRootEl && status && !status.ok) {
    activeRootEl.className = "ctl-status err";
    activeRootEl.textContent = status.message || uiLabel("research_status_unavailable");
  }
  var ocrBox = document.getElementById("r-ocr-diagnostic-box");
  if (ocrBox && status && status.ocr) {
    var reading = ocrReading(status.ocr);
    var badgeClass = reading.badge;
    var labelText = reading.label;
    var guidanceText = reading.guidance;
    ocrBox.style.display = "flex";
    ocrBox.style.alignItems = "center";
    ocrBox.innerHTML = '<span class="badge ' + badgeClass + ' badge-sm">' +
      escapeHtml(labelText) + '</span>' +
      (guidanceText ? '<small class="ctl-note ml-2 text-note">' + escapeHtml(guidanceText) + '</small>' : '');
  }
  return status;
}

(function initResearchSetup() {
  var button = document.getElementById("research-setup-check");
  if (!button) return;
  var ocrText = document.getElementById("setup-ocr-reading");
  var zoteroText = document.getElementById("setup-zotero-reading");
  var diagnostics = document.getElementById("setup-diagnostics");
  async function metadata(path) {
    try {
      var response = await window.LixityComponents.request(API + "/research/" + path);
      if (!response.ok) return {ok: false};
      return await response.json();
    } catch (_) { return {ok: false}; }
  }
  button.addEventListener("click", async function() {
    if (button.disabled) return;
    button.disabled = true;
    button.setAttribute("aria-busy", "true");
    ocrText.textContent = "OCR: " + uiLabel("research_loading");
    zoteroText.textContent = "Zotero: " + uiLabel("research_loading");
    try {
      var results = await Promise.all([metadata("ocr-status"), metadata("zotero-status")]);
      var ocr = results[0];
      var zotero = results[1];
      var reading = ocrReading(ocr.ok ? ocr : null);
      ocrText.textContent = "OCR: " + reading.label + " " + reading.guidance;
      var zoteroReady = zotero.ok && (zotero.status === "ready" || zotero.status === "connected");
      var key = zotero.ok && zotero.status === "ready" ? "setup_zotero_ready"
        : zotero.ok && zotero.status === "connected" ? "setup_zotero_connected" : "setup_zotero_unavailable";
      zoteroText.textContent = uiLabel(key) + " " + uiLabel("setup_library_unchecked");
      // Hide the instructions for whatever this check just found working;
      // showing them beside a success message reads as a contradiction.
      var steps = document.getElementById("setup-zotero-steps");
      if (steps) steps.hidden = zoteroReady;
      var ocrSteps = document.getElementById("setup-ocr-steps");
      if (ocrSteps) {
        var ocrReady = ocr.ok && (ocr.status === "ready" || ocr.tesseract_available === true
          || ocr.worker_configured === true);
        ocrSteps.hidden = ocrReady;
      }
      var safeOcr = {};
      ["status", "backend", "pdftotext_available", "pdftoppm_available", "tesseract_available",
       "requested_languages", "available_languages", "missing_languages"].forEach(function(field) {
        if (Object.prototype.hasOwnProperty.call(ocr, field)) safeOcr[field] = ocr[field];
      });
      diagnostics.textContent = JSON.stringify({ocr: safeOcr, zotero: zotero}, null, 2);
    } finally {
      button.disabled = false;
      button.setAttribute("aria-busy", "false");
    }
  });
})();

async function initResearchUI(freshRead) {
  researchStatus(uiLabel("research_loading"), "loading");
  var status = await refreshResearchProjectInfo(Boolean(freshRead));
  if (status.superseded) return;
  var initBox = document.getElementById("research-init-box");
  var tabs = document.getElementById("research-tabs");
  var toolsEntry = document.getElementById("research-tools-entry");
  if (toolsEntry) toolsEntry.hidden = !status || status.ok !== true || !status.initialized;
  if (toolsEntry && toolsEntry.hidden && window.LixityResearchTools) window.LixityResearchTools.close(false);
  document.querySelectorAll(".research-tab-pane").forEach(function(p) { p.style.display = "none"; });

  if (!status || status.ok !== true) {
    if (initBox) initBox.style.display = "none";
    if (tabs) tabs.style.display = "none";
    researchStatus(uiFormat("research_api_unavailable", { reason: (status && status.message) || uiLabel("research_no_response") }), false);
    return;
  }

  if (!status.initialized) {
    if (initBox) initBox.style.display = "block";
    if (tabs) tabs.style.display = "none";
    document.querySelectorAll(".research-tab-pane").forEach(function(p) { p.style.display = "none"; });
    researchStatus("", true);
    return;
  }
  if (initBox) initBox.style.display = "none";
  if (tabs) tabs.style.display = "flex";
  var activeTab = document.querySelector(".research-tabs button.active");
  var targetPane = activeTab ? "rtab-" + activeTab.dataset.rtab : "rtab-dossiers";
  document.querySelectorAll(".research-tab-pane").forEach(function(p) {
    p.style.display = p.id === targetPane ? "block" : "none";
  });
  researchStatus("", true);
  refreshResearchSources(status, null, freshRead);
  refreshResearchDossiers(status, null, freshRead);
  refreshResearchClaims(status);
  refreshResearchDecisions(status);
  if (activeTab && activeTab.dataset.rtab === "timeline") refreshResearchClaimProjections();
  if (window.LixityResearchTools) window.LixityResearchTools.restore();
}

// Retain the shared manual keyboard tabs while making hidden destinations
// discoverable on narrow screens. Moving the scrollport never selects a view.
(function initResearchNavigation() {
  var tabs = document.getElementById("research-tabs");
  var previous = document.getElementById("research-navigation-previous");
  var next = document.getElementById("research-navigation-next");
  if (!tabs || !previous || !next) return;
  function update() {
    var overflow = tabs.getClientRects().length && tabs.scrollWidth > tabs.clientWidth + 1;
    previous.hidden = next.hidden = !overflow;
    previous.disabled = tabs.scrollLeft <= 1;
    next.disabled = tabs.scrollLeft + tabs.clientWidth >= tabs.scrollWidth - 1;
  }
  previous.addEventListener("click", function() { tabs.scrollBy({left: -tabs.clientWidth * .75}); update(); });
  next.addEventListener("click", function() { tabs.scrollBy({left: tabs.clientWidth * .75}); update(); });
  tabs.addEventListener("scroll", update, {passive: true});
  function reveal(event) {
    var tab = event.target.closest("[data-rtab]");
    if (tab) tab.scrollIntoView({block: "nearest", inline: "nearest"});
    update();
  }
  tabs.addEventListener("focusin", reveal);
  tabs.addEventListener("click", reveal);
  window.addEventListener("resize", update);
  if (typeof ResizeObserver === "function") new ResizeObserver(update).observe(tabs);
  update();
})();

var newDossierFields = ["r-dos-title", "r-dos-tags", "r-dos-eids", "r-dos-body", "r-dos-geography"];

function openResearchDossierComposer() {
  var composer = document.getElementById("r-dos-composer");
  if (!composer || !composer.getClientRects().length) return;
  composer.open = true;
  window.LixityComponents.scrollIntoViewSafe(composer);
  document.getElementById("r-dos-title").focus({preventScroll: true});
}

(function initResearchPaneNavigation() {
  var manager = document.getElementById("research-manager");
  if (!manager) return;
  var serial = 0;
  var dossierComposer = document.getElementById("r-dos-composer");
  if (dossierComposer) dossierComposer.addEventListener("toggle", function() {
    var title = document.getElementById("r-dos-title");
    if (dossierComposer.open && title.getBoundingClientRect().bottom > window.innerHeight) {
      window.LixityComponents.scrollIntoViewSafe(dossierComposer);
    }
  });

  function visible(node) { return node && !node.hidden && node.getClientRects().length; }
  function targetLabel(node) {
    var value = node.dataset.researchNavLabel;
    if (value) return uiLabel(value);
    var heading = node.querySelector(":scope > h2, :scope > h3, :scope > summary");
    return heading ? heading.textContent.trim() : node.id;
  }
  function destination(node, pane) {
    if (node === dossierComposer) {
      openResearchDossierComposer();
    } else {
      if (node.tagName === "DETAILS") node.open = true;
      node.scrollIntoView({block: "start", inline: "nearest"});
      var focusTarget = node.querySelector(":scope > summary, :scope > h2, :scope > h3, [tabindex='-1']");
      if (focusTarget) {
        if (!focusTarget.hasAttribute("tabindex")) focusTarget.setAttribute("tabindex", "-1");
        focusTarget.focus({preventScroll: true});
      }
    }
    window.requestAnimationFrame(function() { pane.dataset.researchNavCurrent = node.id; });
  }
  function render(pane) {
    var existing = pane.querySelector(":scope > .research-pane-navigation");
    if (existing) existing.remove();
    if (!visible(pane)) return;
    var targets = Array.from(pane.querySelectorAll(":scope > [data-research-nav-section], :scope > details[id]")).filter(visible);
    targets = targets.filter(function(target, index) { return targets.indexOf(target) === index; });
    if (targets.length < 2) return;
    var nav = document.createElement("nav");
    nav.className = "research-pane-navigation";
    nav.setAttribute("aria-label", uiLabel("research_panel_navigation"));
    var start = document.createElement("button");
    start.type = "button"; start.className = "ctl ctl-icon";
    if (window.LixityIcons) start.innerHTML = window.LixityIcons.svg("arrow-up", {size: 15});
    else start.textContent = "\u2191";
    start.title = uiLabel("research_panel_start");
    start.dataset.help = uiLabel("research_panel_start");
    start.setAttribute("aria-label", uiLabel("research_panel_start"));
    start.addEventListener("click", function() {
      pane.scrollIntoView({block: "start", inline: "nearest"});
      pane.focus({preventScroll: true});
    });
    nav.appendChild(start);
    targets.forEach(function(target, index) {
      if (!target.id) target.id = pane.id + "-section-" + (index + 1);
      var button = document.createElement("button");
      button.type = "button"; button.className = "ctl ctl-sm";
      var labelText = targetLabel(target);
      var iconName = target.dataset.researchNavIcon;
      if (iconName && window.LixityIcons) {
        button.innerHTML = window.LixityIcons.svg(iconName, {size: 15}) + '<span class="pane-ribbon-label"></span>';
        button.querySelector(".pane-ribbon-label").textContent = labelText;
      } else {
        button.textContent = labelText;
      }
      button.title = labelText;
      button.setAttribute("aria-label", labelText);
      var helpKey = target.dataset.researchNavHelp;
      button.dataset.help = helpKey ? uiLabel(helpKey) : labelText;
      button.setAttribute("aria-controls", target.id);
      button.addEventListener("click", function() {
        nav.querySelectorAll("[aria-current='location']").forEach(function(b) { b.removeAttribute("aria-current"); });
        button.setAttribute("aria-current", "location");
        destination(target, pane);
      });
      nav.appendChild(button);
    });
    pane.prepend(nav);
    if (window.LixityRibbonDensity) window.LixityRibbonDensity.sync(nav);
  }
  function refresh() {
    var current = ++serial;
    window.requestAnimationFrame(function() {
      if (current !== serial) return;
      manager.querySelectorAll(".research-tab-pane, .research-tool-pane").forEach(render);
    });
  }
  manager.querySelectorAll(".research-tab-pane, .research-tool-pane").forEach(function(pane) {
    new MutationObserver(function(mutations) {
      var navigationOnly = mutations.every(function(mutation) {
        return mutation.type === "childList" &&
          Array.from(mutation.addedNodes).concat(Array.from(mutation.removedNodes)).every(function(node) {
          return node.nodeType === 1 && node.classList.contains("research-pane-navigation");
        });
      });
      if (!navigationOnly) refresh();
    }).observe(pane, {childList: true, subtree: true, attributes: true,
      attributeFilter: ["hidden", "style", "open"]});
  });
  manager.addEventListener("click", function(event) {
    if (event.target.closest("[data-rtab]")) window.setTimeout(refresh, 0);
  });
  window.addEventListener("resize", refresh, {passive: true});
  refresh();
  window.LixityResearchPaneNavigation = {refresh: refresh};
})();

// Display an existing tab without reading or replacing its draft/detail DOM.
// Ordinary tab actions below still refresh their records explicitly.
function showResearchTab(tabBtn) {
  if (!tabBtn) return;
  if (window.LixityResearchTools && ["search", "review"].includes(tabBtn.dataset.rtab)) {
    window.LixityResearchTools.open(tabBtn.dataset.rtab, document.activeElement);
    return;
  }
  if (window.LixityResearchTools) window.LixityResearchTools.close(false);
  document.querySelectorAll(".research-tabs button").forEach(function(button) {
    var active = button === tabBtn;
    button.classList.toggle("active", active);
    button.setAttribute("aria-selected", String(active));
    button.tabIndex = active ? 0 : -1;
  });
  var targetId = "rtab-" + tabBtn.dataset.rtab;
  document.querySelectorAll(".research-tab-pane").forEach(function(pane) {
    pane.style.display = pane.id === targetId ? "block" : "none";
  });
}

function highlightSearchTerms(text, query) {
  if (!text || !query) return escapeHtml(text || "");
  var terms = query.trim().split(/\s+/).filter(function(t) { return t.length > 0; });
  if (!terms.length) return escapeHtml(text);
  var escapedTerms = terms.map(function(t) { return t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); });
  var regex = new RegExp('(' + escapedTerms.join('|') + ')', 'gi');
  return text.split(regex).map(function(part, index) {
    var escaped = escapeHtml(part);
    return index % 2 ? '<mark class="search-hit">' + escaped + '</mark>' : escaped;
  }).join("");
}

async function searchResearch() {
  var searchRead = ++researchSearchRead;
  var searchContext = researchReadContext();
  var toolContext = window.LixityResearchTools && window.LixityResearchTools.context();
  var query = document.getElementById("r-search-query").value.trim();
  var resultsHost = document.getElementById("research-search-results");
  var status = document.getElementById("research-search-status");
  if (window.LixityResearchTools) window.LixityResearchTools.showResults();
  status.textContent = uiLabel(query ? "research_searching" : "research_query_required");
  resultsHost.innerHTML = '<p class="ctl-note">' + escapeHtml(status.textContent) + '</p>';
  if (!query) return;
  var scopeEl = document.getElementById("r-search-scope");
  var scope = scopeEl.value;
  var scopeLabel = scopeEl.selectedOptions[0].textContent;
  var sres = await researchApiPost("research-search", { query: query, scope: scope });
  if (searchRead !== researchSearchRead || !acceptResearchContext(searchContext, sres) ||
      (window.LixityResearchTools && toolContext !== window.LixityResearchTools.context())) return;
  if (!sres.ok || sres.completeness !== "complete" || !Array.isArray(sres.hits)) {
    status.textContent = sres.message || uiLabel("research_search_failed");
    resultsHost.innerHTML = '<p class="ctl-note">' + escapeHtml(status.textContent) + '</p>';
    return;
  }
  var hits = sres.hits;
  if (!hits.length) {
    var summary = uiFormat("research_no_hits", {query: query});
    var help = uiLabel("research_search_query_help");
    var scopeHint = uiFormat("research_search_scope_hint", {scope: scopeLabel});
    var broaden = scope === "all" ? "" :
      '<button type="button" class="ctl ctl-sm" id="r-search-all-btn">' + escapeHtml(uiLabel("research_search_all_records")) + '</button>';
    resultsHost.innerHTML = '<p class="ctl-note">' + escapeHtml(summary) + '</p>' +
      '<p class="ctl-note">' + escapeHtml(help + " " + scopeHint) + '</p>' + broaden;
    status.textContent = summary + " " + help + " " + scopeHint;
    return;
  }
  if (resultsHost) {
    resultsHost.innerHTML = hits.map(function(h) {
      if (["dossier", "claim", "decision"].indexOf(h.kind) !== -1) {
        var statusLabel = h.kind === "claim"
          ? researchClaimAssessment(h.confidence, h.evidence_counts)
          : h.kind === "decision" ? uiLabel(h.deviation_from_fact ? "research_deliberate_deviation" : "research_no_deviation_recorded") : "";
        return '<div class="research-passage-card">' +
          '<div class="research-card-title section-heading">' + escapeHtml(h.title || "") + '</div>' +
          (statusLabel ? '<div class="decision-status">' + escapeHtml(statusLabel) + '</div>' : '') +
          '<div class="ctl-note">' + escapeHtml(uiLabel("research_revision_kind_" + h.kind)) + ' · ' +
            escapeHtml(uiFormat("research_revision_number", {revision: h.revision})) + '</div>' +
          '<p class="research-passage-quote">' + highlightSearchTerms(h.excerpt || "", query) + '</p>' +
          '<button type="button" class="ctl" data-research-history="' + h.kind + '" data-record-id="' + escapeHtml(h.record_id) + '">' +
            escapeHtml(uiLabel("research_revision_view")) + '</button></div>';
      }
      return '<div class="research-passage-card">' +
        '<div class="research-passage-quote">„' + highlightSearchTerms(h.verbatim || "", query) + '“</div>' +
        '<div class="research-passage-cite">' +
          escapeHtml(uiLabel("research_source")) + ' <strong>' + escapeHtml(h.source_title || "") + '</strong> · ' +
          escapeHtml(uiLabel("research_search_source_version")) +
        '</div>' +
        '<details class="research-details"><summary>' + escapeHtml(uiLabel("research_tools_search_details")) + '</summary>' +
          '<p>' + escapeHtml(h.source_version_id || "") + '</p>' +
          escapeHtml(uiLabel("research_rank_score")) + ': ' + (h.rank_score !== undefined ? Number(h.rank_score).toFixed(2) : '–') + '</details>' +
        '<button type="button" class="ctl" data-research-search-passage="' + escapeHtml(h.passage_id) + '">' + escapeHtml(uiLabel("research_search_read_passage")) + '</button>' +
        researchPassageActions(h.passage_id, h) +
      '</div>';
    }).join("");
  }
  status.textContent = uiCountFormat("research_hits_count", hits.length);
  return;
}

document.addEventListener("submit", function(event) {
  if (event.target.id !== "research-search-form") return;
  event.preventDefault();
  searchResearch();
});

function invalidateResearchSearchResults() {
  ++researchSearchRead;
  document.getElementById("research-search-results")?.replaceChildren();
  document.getElementById("research-search-status")?.replaceChildren();
}

document.addEventListener("input", function(event) {
  if (event.target.id === "r-search-query") invalidateResearchSearchResults();
});

document.addEventListener("change", function(event) {
  if (event.target.id === "r-search-scope") invalidateResearchSearchResults();
  if (event.target.id !== "r-ingest-file") return;
  var clear = document.getElementById("r-ingest-file-clear");
  if (clear) clear.hidden = clear.disabled = !event.target.files || !event.target.files.length;
});

function readResearchSourceFile(file, isPdf) {
  return new Promise(function(resolve, reject) {
    var reader = new FileReader();
    reader.onload = function() {
      var value = String(reader.result || "");
      resolve(isPdf ? value.split(",")[1] || "" : value);
    };
    reader.onerror = reader.onabort = function() { reject(new Error("source_read_failed")); };
    try { if (isPdf) reader.readAsDataURL(file); else reader.readAsText(file); }
    catch (_) { reject(new Error("source_read_failed")); }
  });
}

document.addEventListener("click", async function (event) {
  var comparisonClose = event.target.closest("[data-decision-review-close]");
  if (comparisonClose) {
    collapseDisclosure(comparisonClose.closest("[data-decision-review]"));
    return;
  }
  var comparisonRetry = event.target.closest("[data-decision-review-retry]");
  if (comparisonRetry) {
    loadResearchDecisionComparison(comparisonRetry.closest("[data-decision-review]"));
    return;
  }
  var ackButton = event.target.closest("[data-decision-ack-status]");
  if (ackButton) {
    var pair = ackButton.closest(".research-decision-acknowledgement");
    if (!pair || ackButton.disabled || researchAcknowledgementPending || pair.dataset.decisionAckPending === "1") return;
    var payload = {decision_id: pair.dataset.decisionAckDecision, dossier_id: pair.dataset.decisionAckDossier,
      expected_snapshot: pair.dataset.decisionAckSnapshot,
      expected_decision_revision: Number(pair.dataset.decisionAckDecisionRevision),
      expected_dossier_revision: Number(pair.dataset.decisionAckDossierRevision), status: ackButton.dataset.decisionAckStatus};
    var feedback = pair.querySelector("[data-decision-ack-feedback]");
    var acknowledgementContext = {projectId: pair.dataset.decisionAckProject || null, token: pair.dataset.decisionAckToken};
    if (!acceptResearchContext(acknowledgementContext, {})) {
      feedback.textContent = uiLabel("research_decision_ack_conflict");
      feedback.className = "ctl-status err";
      feedback.hidden = false;
      return;
    }
    var restoreFocus = document.activeElement === ackButton;
    var updatedPair;
    function movedFocus(event) {
      if (event.target !== ackButton && (!updatedPair || !updatedPair.contains(event.target))) restoreFocus = false;
    }
    function movedPointer(event) {
      if (!pair.contains(event.target) && (!updatedPair || !updatedPair.contains(event.target))) restoreFocus = false;
    }
    function stopTrackingFocus() {
      document.removeEventListener("focusin", movedFocus);
      document.removeEventListener("pointerdown", movedPointer);
    }
    document.addEventListener("focusin", movedFocus);
    document.addEventListener("pointerdown", movedPointer);
    researchAcknowledgementPending = true;
    pair.dataset.decisionAckPending = "1";
    ackButton.disabled = true;
    ackButton.setAttribute("aria-busy", "true");
    feedback.hidden = true;
    var acknowledged = await researchApiPost("research-decision-acknowledge", payload);
    if (!pair.isConnected || !acceptResearchContext(acknowledgementContext, acknowledged)) {
      researchAcknowledgementPending = false;
      delete pair.dataset.decisionAckPending;
      ackButton.disabled = false;
      ackButton.removeAttribute("aria-busy");
      stopTrackingFocus();
      return;
    }
    delete pair.dataset.decisionAckPending;
    if (!acknowledged.ok) {
      ackButton.disabled = false;
      ackButton.removeAttribute("aria-busy");
      feedback.className = "ctl-status err";
      feedback.textContent = acknowledged.http_status === 409 ? uiLabel("research_decision_ack_conflict") :
        uiFormat("research_decision_ack_failed", {reason: acknowledged.message || uiLabel("wizard_unknown_error")});
      feedback.hidden = false;
      researchAcknowledgementPending = false;
      if (restoreFocus && (document.activeElement === ackButton || document.activeElement === document.body)) ackButton.focus();
      stopTrackingFocus();
      return;
    }
    var replacement = document.createElement("div");
    replacement.innerHTML = researchDecisionAcknowledgement({decisionId: payload.decision_id,
      decisionRevision: payload.expected_decision_revision, dossierId: payload.dossier_id,
      dossierRevision: payload.expected_dossier_revision, snapshot: acknowledged.snapshot,
      acknowledgement: {current: true, status: acknowledged.status}});
    advanceResearchDecisionComparisons(payload, acknowledged);
    document.querySelectorAll(".research-decision-acknowledgement").forEach(function(displayed) {
      if (displayed.dataset.decisionAckSnapshot !== payload.expected_snapshot) return;
      displayed.dataset.decisionAckSnapshot = acknowledged.snapshot;
      if (displayed.dataset.decisionAckDecision === payload.decision_id && displayed.dataset.decisionAckDossier === payload.dossier_id &&
          Number(displayed.dataset.decisionAckDecisionRevision) === payload.expected_decision_revision &&
          Number(displayed.dataset.decisionAckDossierRevision) === payload.expected_dossier_revision) {
        acknowledgeEditorialFlags(displayed, acknowledged.status);
        var next = replacement.firstElementChild.cloneNode(true);
        displayed.replaceWith(next);
        if (displayed === pair) updatedPair = next;
      }
    });
    if (restoreFocus && updatedPair && document.activeElement === document.body) updatedPair.querySelector("button").focus();
    await refreshResearchEditorialReview({expectedSnapshot: acknowledged.snapshot});
    researchAcknowledgementPending = false;
    if (restoreFocus && updatedPair && !updatedPair.isConnected && document.activeElement === document.body) {
      var nextButton = document.querySelector("#research-editorial-review [data-decision-ack-status]");
      (nextButton || document.getElementById("r-review-refresh")).focus();
    }
    stopTrackingFocus();
    return;
  }
  var impactButton = event.target.closest("[data-decision-impact]");
  if (impactButton) {
    if (impactButton.parentElement.open) return;
    var impactHost = impactButton.parentElement.querySelector(".research-details-body");
    var impactContext = researchReadContext();
    var impactRequest = impactHost._decisionImpactRequest = (impactHost._decisionImpactRequest || 0) + 1;
    impactHost.textContent = uiLabel("research_loading");
    var impact = await researchApiGet("research/decision-impact?id=" + encodeURIComponent(impactButton.dataset.decisionImpact));
    if (!impactHost.isConnected || impactRequest !== impactHost._decisionImpactRequest || !impactButton.parentElement.open) return;
    if (!acceptResearchContext(impactContext, impact)) {
      impactHost.textContent = uiLabel("research_decision_ack_conflict");
      return;
    }
    if (impact.ok && (impact.schema_version !== "research-decision-impact-local/1" || !impact.snapshot ||
        !impact.decision || impact.decision.id !== impactButton.dataset.decisionImpact || !Array.isArray(impact.dossiers))) {
      impactHost.textContent = uiLabel("research_status_unavailable");
      return;
    }
    impactHost.innerHTML = impact.ok ?
      '<p class="ctl-note">' + escapeHtml(uiLabel("research_editorial_decision_date")) + ': ' + researchEditorialTime(impact.decision.created_at) + '</p>' +
      (impact.unlinked ? '<p>' + escapeHtml(uiLabel("research_editorial_no_linked_dossier")) + '</p>' : impact.dossiers.map(function(dossier) {
        return researchAffectedDossier(dossier, impact);
      }).join("")) :
      '<p>' + escapeHtml(impact.message || uiLabel("research_status_unavailable")) + '</p>';
    return;
  }
  if (event.target.closest("#r-review-refresh")) {
    refreshResearchEditorialReview();
    return;
  }
  var globalRecords = event.target.closest("[data-research-global]");
  if (globalRecords) {
    var globalTab = document.querySelector('.research-tabs [data-rtab="' + globalRecords.dataset.researchGlobal + '"]');
    if (globalTab) {
      switchActiveView("research");
      globalTab.click(); globalTab.focus();
    }
    return;
  }
  var contextualClaim = event.target.closest("[data-dossier-claim]");
  var contextualDecision = event.target.closest("[data-dossier-decision]");
  if (contextualClaim || contextualDecision) {
    var forContextClaim = Boolean(contextualClaim);
    var contextSelect = document.getElementById(forContextClaim ? "r-claim-dossier-select" : "r-decision-dossier-select");
    contextSelect.value = forContextClaim ? contextualClaim.dataset.dossierClaim : contextualDecision.dataset.dossierDecision;
    document.querySelector('[data-rtab="' + (forContextClaim ? "claims" : "decisions") + '"]').click();
    document.getElementById(forContextClaim ? "r-claim-options" : "r-decision-options").open = true;
    var contextTitle = document.getElementById(forContextClaim ? "r-claim-title" : "r-decision-title");
    revealDisclosures(contextTitle);
    contextTitle.focus();
    return;
  }
  var passageBtn = event.target.closest("[data-use-passage]");
  if (passageBtn) {
    var forClaim = passageBtn.dataset.usePassage === "claim";
    var passageField = document.getElementById(forClaim ? "r-link-passage-id" : "r-dos-eids");
    if (!passageField) return;
    if (forClaim) {
      var passageContext = researchPassageContexts[passageBtn.dataset.passageId];
      if (passageContext) {
        prepareResearchEvidenceDraft(passageBtn.dataset.passageId, "", passageContext);
        return;
      }
      passageField.value = passageBtn.dataset.passageId;
    } else {
      var passageId = passageBtn.dataset.passageId;
      var selectedOption = Array.from(passageField.options).find(function(option) { return option.value === passageId; });
      if (!selectedOption) {
        selectedOption = new Option(researchPassageLabel(researchPassageContexts[passageId]), passageId);
        passageField.add(selectedOption);
      }
      if (window.LixityComponents) window.LixityComponents.syncEmptySelect(passageField);
      selectedOption.selected = true;
    }
    switchActiveView("research");
    document.querySelector('[data-rtab="' + (forClaim ? 'claims' : 'dossiers') + '"]').click();
    revealDisclosures(passageField);
    passageField.focus();
    return;
  }

  var detailsBtn = event.target.closest("[data-research-detail]");
  if (detailsBtn) {
    var detailHost = detailsBtn.parentElement.querySelector(".research-details-body");
    if (detailsBtn.parentElement.open) return;
    detailHost.textContent = uiLabel("research_details_loading");
    var isSource = detailsBtn.dataset.researchDetail === "source";
    if (isSource && window.LixityResearchTools) window.LixityResearchTools.sourceChanged(detailsBtn.dataset.recordId);
    var sourceSelectionProject = researchSelectionProjectId;
    var detailContext = researchReadContext();
    var detailRead = detailHost._detailRead = (detailHost._detailRead || 0) + 1;
    var sourceSelectionRead = isSource ? (detailHost._selectionRead = (detailHost._selectionRead || 0) + 1) : null;
    var detail = await researchApiGet("research/" + (isSource ? "sources" : "dossiers") + "?id=" + encodeURIComponent(detailsBtn.dataset.recordId));
    function detailCurrent() {
      return detailHost.isConnected && detailRead === detailHost._detailRead &&
        detailsBtn.parentElement.open && detailContext.token === researchContextToken() &&
        detailContext.projectId === researchSelectionProjectId;
    }
    if (!detailCurrent() || !acceptResearchContext(detailContext, detail)) return;
    if (detail.ok && detail.id !== detailsBtn.dataset.recordId) return;
    if (isSource && (!detailHost.isConnected || sourceSelectionProject !== researchSelectionProjectId ||
        sourceSelectionRead !== detailHost._selectionRead || !detailsBtn.parentElement.open)) return;
    if (!detail.ok) {
      detailHost.textContent = detail.message || uiLabel(isSource ? "research_load_sources_failed" : "research_load_dossiers_failed");
      return;
    }
    if (isSource) {
      clearResearchSourceSelections();
      detailHost._researchSource = detail;
      detailHost._researchSourceCurrent = detailCurrent;
      if (window.LixityResearchTools) window.LixityResearchTools.sourceChanged(detail.id, detail.version_id);
      var compareAction = window.LixityResearchTools ? window.LixityResearchTools.sourceAction(detail) : "";
      var context = detail.context || {};
      var external = context.external_reference;
      var sourceReturn = external ? zoteroOpenLink(external.library, external.item_key) : "";
      var original = window.LixitySite.readOnly && window.LixitySite.resourceUrl(window.LixitySite.snapshotEndpoint("site-resource",
        {source_id: detail.id, version_id: detail.version_id}));
      var captureContext = compareAction + (!window.LixitySite.readOnly ? '<p class="ctl-note">' + escapeHtml(uiLabel("research_captures_hint")) + '</p>' : '') +
        (original ? '<p><a data-site-original-source href="' + escapeHtml(original) + '" download>' +
          escapeHtml(uiLabel("site_source_original")) + '</a></p>' : '') +
        (sourceReturn ? '<p>' + sourceReturn + '</p>' : '');
      var contextRows = ["genre", "created_period", "depicted_period", "place", "perspective", "original_language", "is_translation", "provenance_note", "origin_url"].filter(function(key) {
        return context[key] !== null && context[key] !== undefined && context[key] !== "";
      }).map(function(key) {
        var value = typeof context[key] === "boolean" ? uiLabel(context[key] ? "ctx_yes" : "ctx_no") : context[key];
        return '<dt>' + escapeHtml(uiLabel("ctx_" + key)) + '</dt><dd>' + escapeHtml(value) + '</dd>';
      }).join("");
      var nontextMedia = ["application/pdf", "video/mp4", "video/webm"].includes(detail.media_type) && !detail.text && !(detail.passages || []).length;
      if (["image/png", "image/jpeg"].includes(detail.media_type) || nontextMedia) {
        detailHost.innerHTML = captureContext + '<p class="ctl-note">' + escapeHtml(uiLabel("research_context_unverified")) + '</p>' +
          (window.LixityDossierImages ? window.LixityDossierImages.sourcePreviewHtml(detail, sourceSelectionProject) : '') +
          '<p><strong>' + escapeHtml(detail.media_type) + '</strong> · ' + escapeHtml(uiLabel(nontextMedia ? "media_limits" : "image_text_unavailable")) + '</p>' +
          (contextRows ? '<h4>' + escapeHtml(uiLabel("research_source_context")) + '</h4><dl>' + contextRows + '</dl>' : '');
        return;
      }
      var fullDocText = detail.text || (detail.passages || []).map(function(p) { return p.verbatim; }).join("\n\n");
      if (detail.media_type === "application/pdf" && window.LixityDossierImages) {
        captureContext += window.LixityDossierImages.sourcePreviewHtml(detail, sourceSelectionProject);
      }
      if (window.LixitySite.readOnly && !detail.text) captureContext += '<p class="ctl-note site-source-excerpts">' +
        escapeHtml(uiLabel("site_source_excerpts")) + '</p>';
      var docRendered = fullDocText ? renderSafeMarkdown(fullDocText) : '<p class="ctl-note">' + escapeHtml(uiLabel("research_no_records")) + '</p>';
      var passagesCount = detail.passages ? detail.passages.length : 0;
      var passagesHtml = (detail.passages || []).map(function(p) {
        return researchCitationHtml({availability: "available", passage_id: p.id, verbatim: p.verbatim, source_title: detail.title});
      }).join("");
      detailHost._selectionDetail = {projectId: sourceSelectionProject, title: detail.title,
        passages: (detail.passages || []).map(function(p) {return Object.assign({}, p, {plain: selectionPlainText(p.verbatim)});})};

      detailHost.innerHTML = captureContext + '<p class="ctl-note">' + escapeHtml(uiLabel("research_context_unverified")) + '</p>' +
        (contextRows ? '<h4>' + escapeHtml(uiLabel("research_source_context")) + '</h4><dl>' + contextRows + '</dl>' : '') +
        '<div class="research-source-view-bar">' +
          '<div class="row gap-2">' +
            '<button type="button" class="ctl ctl-sm active" data-source-view="doc" aria-pressed="true">📄 ' + escapeHtml(uiLabel("research_doc_view")) + '</button>' +
            '<button type="button" class="ctl ctl-sm" data-source-view="passages" aria-pressed="false">🔍 ' + escapeHtml(uiLabel("research_passages_view")) + ' (' + passagesCount + ')</button>' +
          '</div>' +
          '<button type="button" class="ctl ctl-sm research-source-toggle" data-source-toggle>' + escapeHtml(uiLabel("research_show_source")) + '</button>' +
        '</div>' +
        (!window.LixitySite.readOnly ? '<div class="selection-toolbar"><button type="button" class="ctl selection-use" disabled>' +
          escapeHtml(uiLabel("selection_use")) + '</button><p class="ctl-note selection-reading" role="status">' +
          escapeHtml(uiLabel("selection_hint")) + '</p></div>' : '') +
        '<div class="research-source-doc-wrap">' +
          '<div class="research-prose markdown-body research-source-doc-rendered">' + docRendered + '</div>' +
          '<pre class="research-source-doc-raw" hidden>' + escapeHtml(fullDocText) + '</pre>' +
        '</div>' +
        '<div class="research-source-passages-wrap" hidden>' +
          '<h4>' + escapeHtml(uiLabel("research_passages")) + '</h4>' +
          passagesHtml +
        '</div>';
      // HTML parsing normalizes CRLF and an initial pre newline. Preserve the
      // retained text exactly so raw selections use the API's passage offsets.
      detailHost.querySelector(".research-source-doc-raw").textContent = fullDocText;
    } else {
      detailHost.innerHTML = researchDossierDetailHtml(detail);
      enhanceResearchDossierClaims(detailHost, detail, detailCurrent);
    }
    return;
  }

  var sourceToggleBtn = event.target.closest("[data-source-toggle]");
  if (sourceToggleBtn) {
    clearResearchSourceSelections();
    window.getSelection().removeAllRanges();
    var wrap = sourceToggleBtn.closest(".research-dossier-body-wrap");
    if (!wrap) wrap = sourceToggleBtn.parentElement.parentElement.querySelector(".research-source-doc-wrap");
    if (wrap) {
      var rendered = wrap.querySelector(".research-dossier-body-rendered, .research-source-doc-rendered");
      var source = wrap.querySelector(".research-dossier-body-source, .research-source-doc-raw");
      if (rendered && source) {
        var isSource = !source.hidden;
        source.hidden = isSource;
        rendered.hidden = !isSource;
        sourceToggleBtn.textContent = uiLabel(isSource ? "research_show_source" : "research_show_preview");
      }
    }
    return;
  }

  var sourceViewBtn = event.target.closest("[data-source-view]");
  if (sourceViewBtn) {
    clearResearchSourceSelections();
    window.getSelection().removeAllRanges();
    var bar = sourceViewBtn.closest(".research-source-view-bar");
    if (bar) {
      var host = bar.parentElement;
      var docWrap = host.querySelector(".research-source-doc-wrap");
      var passWrap = host.querySelector(".research-source-passages-wrap");
      var toggleRawBtn = bar.querySelector("[data-source-toggle]");
      bar.querySelectorAll("[data-source-view]").forEach(function(button) {
        var selected = button === sourceViewBtn;
        button.classList.toggle("active", selected);
        button.setAttribute("aria-pressed", String(selected));
      });
      var isDoc = sourceViewBtn.dataset.sourceView === "doc";
      if (docWrap) docWrap.hidden = !isDoc;
      if (passWrap) passWrap.hidden = isDoc;
      if (toggleRawBtn) toggleRawBtn.style.display = isDoc ? "inline-block" : "none";
    }
    return;
  }

  var viewBtn = event.target.closest("[data-claim-view]");
  if (viewBtn) {
    document.querySelectorAll("[data-claim-view]").forEach(function(button) {
      var selected = button === viewBtn;
      button.classList.toggle("active", selected);
      button.setAttribute("aria-pressed", String(selected));
    });
    var showTimeline = viewBtn.dataset.claimView === "timeline";
    var targetTab = document.getElementById(showTimeline ? "research-tab-timeline" : "research-tab-claims");
    if (targetTab) showResearchTab(targetTab);
    if (showTimeline) refreshResearchClaimProjections();
    document.dispatchEvent(new CustomEvent("lixity:viewchange"));
    return;
  }

  var tabBtn = event.target.closest("[data-rtab]");
  if (tabBtn) {
    if (["search", "review"].includes(tabBtn.dataset.rtab)) {
      if (window.LixityResearchTools) window.LixityResearchTools.open(tabBtn.dataset.rtab, tabBtn);
      return;
    }
    clearResearchSourceSelections();
    showResearchTab(tabBtn);
    var targetId = "rtab-" + tabBtn.dataset.rtab;
    if (tabBtn.dataset.rtab === "sources") refreshResearchSources();
    if (tabBtn.dataset.rtab === "dossiers") refreshResearchDossiers();
    if (tabBtn.dataset.rtab === "claims") { refreshResearchClaims(); refreshResearchClaimProjections(); }
    if (tabBtn.dataset.rtab === "timeline") refreshResearchClaimProjections();
    if (tabBtn.dataset.rtab === "decisions") refreshResearchDecisions();
    document.dispatchEvent(new CustomEvent("lixity:viewchange"));
    if (window.LixityMotion) window.LixityMotion.view(document.getElementById(targetId));
    return;
  }

  var initBtn = event.target.closest("#r-init-btn");
  if (initBtn) {
    var titleInput = document.getElementById("r-init-title");
    var res = await researchApiPost("research-init", { title: titleInput ? titleInput.value : "" });
    researchStatus(res.ok ? uiLabel("research_init_complete") : res.message, res.ok);
    if (res.ok) initResearchUI(true);
    return;
  }

  var clearFile = event.target.closest("#r-ingest-file-clear");
  if (clearFile) {
    var chosenFile = document.getElementById("r-ingest-file");
    if (chosenFile) chosenFile.value = "";
    clearFile.hidden = clearFile.disabled = true;
    return;
  }

  var ingestBtn = event.target.closest("#r-ingest-btn");
  if (ingestBtn) {
    if (ingestBtn.disabled) return;
    var retCheck = document.getElementById("r-ingest-retention");
    var originEl = document.getElementById("r-ingest-origin-url");
    var titleEl = document.getElementById("r-ingest-title");
    var tagsEl = document.getElementById("r-ingest-tags");
    var textEl = document.getElementById("r-ingest-text");
    var fileEl = document.getElementById("r-ingest-file");
    var file = fileEl && fileEl.files && fileEl.files[0];
    var enteredText = textEl ? textEl.value : "";
    if (!retCheck || !retCheck.checked) {
      researchFormStatus(ingestBtn, uiLabel("research_retention_required"), "err");
      return;
    }
    if (file && enteredText) {
      researchFormStatus(ingestBtn, uiLabel("research_source_choose_one"), "err");
      return;
    }
    if (!file && !enteredText.trim()) {
      researchFormStatus(ingestBtn, uiLabel("research_source_required"), "err");
      return;
    }
    var originUrl = originEl ? originEl.value.trim() : "";
    if (originUrl) {
      try {
        var parsedOrigin = new URL(originUrl);
        if (!["http:", "https:"].includes(parsedOrigin.protocol) || parsedOrigin.username || parsedOrigin.password || /[\s\\]/.test(originUrl)) throw new Error("invalid");
      } catch (_) {
        researchFormStatus(ingestBtn, uiLabel("research_origin_url_invalid"), "err");
        if (originEl) originEl.focus();
        return;
      }
    }
    var fields = ["r-ingest-title", "r-ingest-tags", "r-ingest-origin-url", "r-ingest-text", "r-ingest-file", "r-ingest-retention"];
    var submitted = fieldSnapshot(fields), context = researchReadContext();
    var filename = file ? file.name : "", isPdf = Boolean(file && filename.toLowerCase().endsWith(".pdf"));
    var payload = {
      title: (titleEl && titleEl.value.trim()) || filename || uiLabel("research_tab_sources"),
      filename: filename, origin_url: originUrl || null,
      tags: (tagsEl && tagsEl.value) ? tagsEl.value.split(",").map(function(t) {return t.trim();}).filter(Boolean) : [],
      allow_retention: true
    };
    var setButtonPending = window.LixityComponents.setButtonPending;
    setButtonPending(ingestBtn, true);
    researchFormStatus(ingestBtn, uiLabel(file ? "research_ingesting_reading" : "research_ingesting_extracting"), "loading");
    try {
      var content = file ? await readResearchSourceFile(file, isPdf) : enteredText;
      if (!ingestBtn.isConnected) return;
      if (!acceptResearchContext(context, {})) { researchFormStatus(ingestBtn, "", ""); return; }
      if (!retCheck.checked) {
        researchFormStatus(ingestBtn, uiLabel("research_retention_required"), "err");
        return;
      }
      if (file && (!fileEl.files || fileEl.files[0] !== file)) {
        researchFormStatus(ingestBtn, uiLabel("research_file_selection_changed"), "err");
        return;
      }
      payload[isPdf ? "content_base64" : "content"] = content;
      researchFormStatus(ingestBtn, uiLabel("research_ingesting_extracting"), "loading");
      var res = await researchApiPost("research-ingest", payload);
      if (!ingestBtn.isConnected) return;
      if (!acceptResearchContext(context, res)) { researchFormStatus(ingestBtn, "", ""); return; }
      var msg = res.ok ? uiLabel("research_ingest_complete") : (res.message || uiLabel("research_status_unavailable"));
      if (res.ok && res.passages) msg += " (" + uiCountFormat("research_passages_count", res.passages) + ")";
      if (res.ok && Array.isArray(res.warnings) && res.warnings.length) msg += " " + res.warnings.join(" ");
      researchFormStatus(ingestBtn, msg, res.ok ? "ok" : "err");
      if (res.ok) {
        if (JSON.stringify(fieldSnapshot(fields)) === JSON.stringify(submitted) &&
            (!file || (fileEl.files && fileEl.files[0] === file))) {
          [titleEl, tagsEl, originEl, textEl, fileEl].forEach(function(field) {if (field) field.value = "";});
          retCheck.checked = false;
          var clear = document.getElementById("r-ingest-file-clear");
          if (clear) clear.hidden = clear.disabled = true;
        }
        refreshResearchSources(null, null, true);
      }
    } catch (error) {
      if (ingestBtn.isConnected && acceptResearchContext(context, {})) {
        researchFormStatus(ingestBtn, error && error.message === "source_read_failed" ?
          uiLabel("research_file_read_failed") : (error && error.message || uiLabel("research_status_unavailable")), "err");
      }
    } finally {
      setButtonPending(ingestBtn, false);
    }
    return;
  }

  var searchAllBtn = event.target.closest("#r-search-all-btn");
  if (searchAllBtn) {
    var scopeSel = document.getElementById("r-search-scope");
    if (scopeSel) scopeSel.value = "all";
    var sBtn = document.getElementById("r-search-btn");
    if (sBtn) {
      sBtn.focus({preventScroll: true});
      sBtn.click();
    }
    return;
  }

  var discardDossier = event.target.closest("#r-dos-discard-btn");
  if (discardDossier) {
    var createDossier = document.getElementById("r-dos-create-btn");
    if (createDossier.disabled) return;
    var draft = fieldSnapshot(newDossierFields);
    var hasDraft = newDossierFields.some(function(id) {
      return draft[id].length && (id !== "r-dos-geography" || draft[id] !== "[]");
    });
    if (hasDraft) {
      var draftContext = researchReadContext();
      var discardConfirmed = await window.LixityComponents.confirmAction(uiLabel("research_dossier_discard_confirm"),
        uiLabel("research_dossier_draft_revision_discard"));
      if (!discardConfirmed || !discardDossier.isConnected || createDossier.disabled ||
          !acceptResearchContext(draftContext, {}) ||
          JSON.stringify(fieldSnapshot(newDossierFields)) !== JSON.stringify(draft)) return;
    }
    clearResearchFields(newDossierFields);
    window.LixityComponents.setStatus(createDossier.id + "-status", "");
    var composer = discardDossier.closest("details");
    composer.open = false;
    composer.querySelector("summary").focus();
    window.LixityResearchDrafts?.syncDesktopDirty();
    return;
  }

  var dosBtn = event.target.closest("#r-dos-create-btn");
  if (dosBtn) {
    if (dosBtn.disabled) return;
    var dTitle = document.getElementById("r-dos-title");
    var dTags = document.getElementById("r-dos-tags");
    var dEids = document.getElementById("r-dos-eids");
    var dBody = document.getElementById("r-dos-body");
    var titleVal = dTitle ? dTitle.value.trim() : "";
    if (!titleVal) { researchFormStatus(dosBtn, uiLabel("research_dossier_title_required"), "err"); return; }
    var tagsArr = (dTags && dTags.value) ? dTags.value.split(",").map(function(t){ return t.trim(); }).filter(Boolean) : [];
    var eidsArr = dEids ? Array.from(dEids.selectedOptions).map(function(option) { return option.value; }) : [];
    var dGeography = document.getElementById("r-dos-geography"), geography = null;
    try { if (dGeography && dGeography._geographyEditor) geography = dGeography._geographyEditor.read(); }
    catch (error) { researchFormStatus(dosBtn, error.message || uiLabel("geography_invalid"), "err"); return; }
    var discardButton = document.getElementById("r-dos-discard-btn");
    discardButton.disabled = true;
    try {
      await submitResearchForm(dosBtn, "research-dossier", {
        title: titleVal,
        body: dBody ? dBody.value : "",
        tags: tagsArr,
        evidence_ids: eidsArr,
        geography: geography
      }, newDossierFields, newDossierFields, "research_dossier_complete",
      function() { refreshResearchDossiers(null, null, true); });
    } finally {
      discardButton.disabled = false;
    }
    return;
  }

  var termSearchBtn = event.target.closest("[data-term-search]");
  if (termSearchBtn) {
    var termToSearch = termSearchBtn.dataset.termSearch;
    if (termToSearch) {
      if (typeof switchActiveView === "function") switchActiveView("analysis");
      else {
        var aTab = document.querySelector('[data-view="analysis"]');
        if (aTab) aTab.click();
      }
      if (window.LixityWorkbench && window.LixityWorkbench.state().surface !== "document") {
        window.LixityWorkbench.dispatch({ type: "surface", value: "document" });
      }
      var searchInput = document.getElementById("text-search");
      if (searchInput) {
        searchInput.value = termToSearch;
        searchInput.dispatchEvent(new Event("input", { bubbles: true }));
        searchInput.focus({ preventScroll: true });
      }
    }
    return;
  }

  var jumpChBtn = event.target.closest("[data-jump-chapter]");
  if (jumpChBtn) {
    var chNumToJump = jumpChBtn.dataset.jumpChapter;
    if (chNumToJump) {
      if (typeof switchActiveView === "function") switchActiveView("analysis");
      else {
        var aTab2 = document.querySelector('[data-view="analysis"]');
        if (aTab2) aTab2.click();
      }
      var targetCh = document.getElementById("ch-" + chNumToJump);
      if (targetCh) {
        if (typeof revealChapter === "function") revealChapter(targetCh);
        if (typeof scrollAndFlash === "function") scrollAndFlash(targetCh, { analysisVisible: true });
        else targetCh.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    }
    return;
  }

  var claimBtn = event.target.closest("#r-claim-create-btn");
  if (claimBtn) {
    if (claimBtn.disabled) return;
    var cTitle = document.getElementById("r-claim-title");
    var cConf = document.getElementById("r-claim-confidence");
    var cTags = document.getElementById("r-claim-tags");
    var cStmt = document.getElementById("r-claim-statement");
    var cTime = document.getElementById("r-claim-time");
    var cPlace = document.getElementById("r-claim-place");
    var cActors = document.getElementById("r-claim-actors");
    var cDossier = document.getElementById("r-claim-dossier-select");

    var titleVal = cTitle ? cTitle.value.trim() : "";
    var stmtVal = cStmt ? cStmt.value.trim() : "";
    if (!titleVal || !stmtVal) {
      researchFormStatus(claimBtn, uiLabel("research_claim_required"), "err");
      return;
    }
    var tagsArr = (cTags && cTags.value) ? cTags.value.split(",").map(function(t){ return t.trim(); }).filter(Boolean) : [];
    var actorsArr = (cActors && cActors.value) ? cActors.value.split(",").map(function(a){ return a.trim(); }).filter(Boolean) : [];

    await submitResearchForm(claimBtn, "research-claim-add", {
      title: titleVal,
      statement: stmtVal,
      confidence: cConf ? cConf.value : "hypothetical",
      time_period: cTime ? cTime.value.trim() : "",
      place: cPlace ? cPlace.value.trim() : "",
      actors: actorsArr,
      dossier_id: cDossier ? cDossier.value : "",
      tags: tagsArr
    }, ["r-claim-title", "r-claim-statement", "r-claim-tags", "r-claim-time", "r-claim-place",
      "r-claim-actors", "r-claim-confidence", "r-claim-dossier-select"],
      ["r-claim-title", "r-claim-statement", "r-claim-tags", "r-claim-time", "r-claim-place", "r-claim-actors"],
      "research_claim_complete", refreshResearchClaims);
    return;
  }

  var matrixBtn = event.target.closest("#r-claim-matrix-btn");
  if (matrixBtn) {
    if (matrixBtn.disabled) return;
    var matrixContext = researchReadContext();
    matrixBtn.disabled = true; matrixBtn.setAttribute("aria-busy", "true");
    try {
      var resp = await researchApiGet("research/matrix?format=md", "markdown");
      if (!acceptResearchContext(matrixContext, resp)) return;
      if (!resp.ok) {
        researchFormStatus(matrixBtn, resp.message || uiLabel("research_matrix_failed"), "err");
        return;
      }
      var mdText = resp.text;
      var blob = new Blob([mdText], { type: "text/markdown;charset=utf-8" });
      var url = URL.createObjectURL(blob);
      var a = document.createElement("a");
      a.href = url;
      a.download = "claim-evidence-matrix.md";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      researchFormStatus(matrixBtn, uiLabel("research_matrix_saved"), "ok");
    } catch (e) {
      researchFormStatus(matrixBtn, uiLabel("research_matrix_failed"), "err");
    } finally { matrixBtn.disabled = false; matrixBtn.removeAttribute("aria-busy"); }
    return;
  }

  var linkEvBtn = event.target.closest("#r-link-evidence-btn");
  if (linkEvBtn) {
    if (linkEvBtn.disabled) return;
    var lClaim = document.getElementById("r-link-claim-select");
    var lPassage = document.getElementById("r-link-passage-id");
    var lRel = document.getElementById("r-link-relation");
    var lRat = document.getElementById("r-link-rationale");

    var claimVal = lClaim ? lClaim.value.trim() : "";
    var passageVal = lPassage ? lPassage.value.trim() : "";
    if (researchEvidenceDraft && (researchEvidenceDraft.projectId !== researchSelectionProjectId ||
        researchEvidenceDraft.token !== researchContextToken() ||
        researchEvidenceDraft.passageId !== passageVal)) {
      discardResearchEvidenceDraft();
      researchStatus(uiLabel("selection_invalid"), false);
      return;
    }
    if (!claimVal || !passageVal) {
      researchStatus(uiLabel("research_link_required"), false);
      return;
    }

    var submittedDraft = researchEvidenceDraft;
    var evidenceContext = researchReadContext();
    var reviewed = researchEvidenceReview;
    if (researchContextToken() && (!reviewed || reviewed.claimId !== claimVal ||
        reviewed.projectId !== researchSelectionProjectId || reviewed.token !== researchContextToken())) {
      researchStatus(uiLabel("selection_invalid"), false); return;
    }
    var submittedRelation = lRel ? lRel.value : "supports";
    var submittedRationale = lRat ? lRat.value.trim() : "";
    linkEvBtn.disabled = true;
    linkEvBtn.setAttribute("aria-busy", "true");
    var lres;
    var linkPayload = {
      claim_id: claimVal,
      passage_id: passageVal,
      relation: submittedRelation,
      rationale: submittedRationale
    };
    if (researchContextToken()) Object.assign(linkPayload, {project_id: reviewed.projectId,
      expected_snapshot: submittedDraft && submittedDraft.sourceSnapshot || reviewed.snapshot,
      expected_claim_revision: reviewed.revision});
    try {lres = await researchApiPost("research-evidence-link", linkPayload);
    } finally {linkEvBtn.disabled = false; linkEvBtn.removeAttribute("aria-busy");}
    if (!acceptResearchContext(evidenceContext, lres)) return;
    researchStatus(lres.ok ? uiLabel("research_evidence_link_complete") : lres.message, lres.ok);
    if (lres.ok) {
      if (researchEvidenceDraft === submittedDraft && lPassage.value.trim() === passageVal &&
          lClaim.value.trim() === claimVal && (!lRel || lRel.value === submittedRelation) &&
          (!lRat || lRat.value.trim() === submittedRationale)) {
        discardResearchEvidenceDraft();
        if (lRat) lRat.value = "";
      }
      refreshResearchClaims();
    }
    return;
  }

  var decBtn = event.target.closest("#r-decision-create-btn");
  if (decBtn) {
    if (decBtn.disabled) return;
    var decTitle = document.getElementById("r-decision-title");
    var decClaim = document.getElementById("r-decision-claim-select");
    var decRat = document.getElementById("r-decision-rationale");
    var decPlot = document.getElementById("r-decision-plot");
    var decDev = document.getElementById("r-decision-deviation");
    var decDossier = document.getElementById("r-decision-dossier-select");

    var dTitleVal = decTitle ? decTitle.value.trim() : "";
    var dRatVal = decRat ? decRat.value.trim() : "";
    if (!dTitleVal || !dRatVal) {
      researchFormStatus(decBtn, uiLabel("research_decision_required"), "err");
      return;
    }

    await submitResearchForm(decBtn, "research-decision-add", {
      title: dTitleVal,
      rationale: dRatVal,
      claim_id: decClaim ? decClaim.value.trim() : "",
      dossier_ids: decDossier && decDossier.value ? [decDossier.value] : [],
      impact_on_plot: decPlot ? decPlot.value.trim() : "",
      deviation_from_fact: decDev ? decDev.checked : false
    }, ["r-decision-title", "r-decision-rationale", "r-decision-plot", "r-decision-deviation",
      "r-decision-claim-select", "r-decision-dossier-select"],
      ["r-decision-title", "r-decision-rationale", "r-decision-plot", "r-decision-deviation"],
      "research_decision_complete", refreshResearchDecisions);
    return;
  }

  var linkClaimEvidence = event.target.closest("[data-link-claim-evidence]");
  if (linkClaimEvidence) {
    var targetClaim = linkClaimEvidence.dataset.linkClaimEvidence;
    var claimField = document.getElementById("r-link-claim-select");
    var passageField = document.getElementById("r-link-passage-id");
    if (!researchContextToken() || !researchClaimChoices[targetClaim] || !claimField || !passageField) return;
    // An existing evidence draft belongs to its chosen claim. Opening another
    // claim's guidance must not replace that choice or its retained passage.
    if (!claimField.value) {
      claimField.value = targetClaim;
      claimField.dispatchEvent(new Event("change", {bubbles: true}));
    }
    revealDisclosures(claimField);
    var nextField = claimField.value === targetClaim && !passageField.value.trim()
      ? document.getElementById("r-find-passage") : claimField;
    (nextField || claimField).focus();
    return;
  }

  var loadEvBtn = event.target.closest("[data-load-evidence]");
  if (loadEvBtn) {
    var cid = loadEvBtn.dataset.loadEvidence;
    var cardItem = researchClaimCardItems.find(function(entry) { return entry.id === cid; });
    if (!cardItem) return;
    var evidenceToken = researchContextToken();
    var evidenceProject = researchSelectionProjectId;
    cardItem.evidenceHtml = '<span class="ctl-note">' + escapeHtml(uiLabel("research_loading_evidence")) + '</span>';
    renderResearchClaimCards();
    var evData = await researchApiGet("research/claims?claim_id=" + encodeURIComponent(cid));
    if (cardItem !== researchClaimCardItems.find(function(entry) { return entry.id === cid; }) ||
        evidenceToken !== researchContextToken() || evidenceProject !== researchSelectionProjectId) return;
    cardItem.evidenceHtml = researchEvidencePanelHtml(evData, cid);
    renderResearchClaimCards();
    return;
  }
});

document.addEventListener("toggle", function(event) {
  var disclosure = event.target;
  if (!disclosure.matches("[data-decision-review]")) return;
  if (disclosure.open) loadResearchDecisionComparison(disclosure);
  else {
    ++disclosure._decisionReviewRequest;
    disclosure._decisionReviewPending = false;
  }
}, true);

function researchEvidencePanelHtml(evData, claimId) {
  var links = evData.evidence_links;
  var renderable = Array.isArray(links) && links.every(function(link) {
    if (!link || typeof link !== "object" || Array.isArray(link)) return false;
    var cite = link.citation || {};
    // Optional metadata may be absent. Objects in text/number fields can fail
    // JSON value coercion and must not strand the panel in its loading state.
    return [link.id, link.relation, link.passage_id, link.rationale, link.revision,
      link.claim_revision, link.claim_latest_revision, cite.source_title, cite.verbatim].every(function(value) {
      return value === null || typeof value !== "object";
    });
  });
  if (!evData.ok || !renderable) {
    return '<p class="ctl-note">' + escapeHtml(evData.message || uiLabel("research_load_evidence_failed")) + '</p>' +
      '<button type="button" class="ctl ctl-compact" data-load-evidence="' + escapeHtml(claimId) + '">' +
      escapeHtml(uiLabel("research_load_evidence")) + '</button>';
  }
  if (!links.length) {
    var canLink = !window.LixitySite.readOnly && researchContextToken() && researchClaimChoices[claimId] && document.getElementById("r-link-composer");
    return '<p class="ctl-note">' + escapeHtml(uiLabel("research_no_linked_evidence")) + '</p>' +
      (canLink ? '<button type="button" class="ctl ctl-compact" data-link-claim-evidence="' + escapeHtml(claimId) + '">' +
      escapeHtml(uiLabel("research_link_heading")) + '</button>' : '');
  }
  return '<div class="research-block-heading">' + escapeHtml(uiCountFormat("research_linked_evidence_count", links.length)) + '</div>' +
      links.map(function(l) {
        var relBadge = '<span class="research-badge badge-neutral research-relation-badge">' + escapeHtml(uiLabel("research_relation_" + l.relation)) + '</span>';
        var cite = l.citation || {};
        var unavailable = Boolean(cite.error) || !cite.availability;
        var withdrawn = cite.availability === "withdrawn";
        var availability = unavailable ? uiLabel("research_evidence_unavailable") : (withdrawn ? uiLabel("research_evidence_withdrawn_context") : uiLabel("research_evidence_retained_unreviewed"));
        var quote = !unavailable && cite.verbatim ? '„' + escapeHtml(cite.verbatim) + '“' : '<em>' + escapeHtml(uiLabel("research_no_quote")) + '</em>';
        return '<div class="research-passage-card research-passage-card">' +
          '<div class="research-passage-head">' +
            relBadge +
            '<span class="research-badge ' + (unavailable || withdrawn ? 'badge-warning' : 'badge-neutral') + '">' + escapeHtml(availability) + '</span>' +
            '<span class="ctl-note research-passage-title-note">' + escapeHtml(researchRecordLabel({title:cite.source_title}, "source")) + '</span>' +
          '</div>' +
          '<div class="research-passage-quote">' + quote + '</div>' +
          (l.rationale ? '<div class="ctl-note text-note">' + escapeHtml(l.rationale) + '</div>' : '') +
          (l.revision ? '<div class="ctl-note">' + escapeHtml(uiFormat("research_revision_number", { revision: l.revision })) + '</div>' : '') +
          (l.claim_revision && l.claim_latest_revision && Number(l.claim_revision) < Number(l.claim_latest_revision)
            ? '<div class="ctl-note">' + escapeHtml(uiFormat("research_revision_pinned_claim", { revision: l.claim_revision })) + '</div>' : '') +
          researchRevisionActions("evidence_link", l.id) +
        '</div>';
      }).join("");
}

// Enhanced Markdown Editor for Dossiers and Authored Notes
// Provides formatting toolbar, keyboard shortcuts, smart list continuation,
// auto-closing pairs, and undo history while preserving the native textarea.
(function () {
  "use strict";

  function wrapSelection(textarea, before, after) {
    var start = textarea.selectionStart;
    var end = textarea.selectionEnd;
    var value = textarea.value;
    var selected = value.slice(start, end);

    var replacement = before + selected + after;
    textarea.value = value.slice(0, start) + replacement + value.slice(end);

    // If no text was selected, place cursor between delimiters; otherwise select the wrapped text
    if (start === end) {
      textarea.selectionStart = textarea.selectionEnd = start + before.length;
    } else {
      textarea.selectionStart = start + before.length;
      textarea.selectionEnd = end + before.length;
    }
    textarea.dispatchEvent(new Event("input", { bubbles: true }));
    textarea.focus({preventScroll: true});
  }

  function prefixLines(textarea, prefix) {
    var start = textarea.selectionStart;
    var end = textarea.selectionEnd;
    var value = textarea.value;

    var lineStart = value.lastIndexOf("\n", start - 1) + 1;
    var lineEnd = value.indexOf("\n", end);
    if (lineEnd === -1) lineEnd = value.length;

    var lines = value.slice(lineStart, lineEnd).split("\n");
    var modified = lines.map(function (line) {
      if (line.startsWith(prefix)) return line.slice(prefix.length);
      return prefix + line;
    }).join("\n");

    textarea.value = value.slice(0, lineStart) + modified + value.slice(lineEnd);
    textarea.selectionStart = lineStart;
    textarea.selectionEnd = lineStart + modified.length;
    textarea.dispatchEvent(new Event("input", { bubbles: true }));
    textarea.focus({preventScroll: true});
  }

  function countWords(str) {
    var match = str.trim().match(/\S+/g);
    return match ? match.length : 0;
  }

  function label(key, fallback) {
    var translated = typeof uiLabel === "function" ? uiLabel("editor_" + key.replace(/-/g, "_")) : "";
    return translated && translated.indexOf("editor_") !== 0 ? translated : fallback;
  }

  function mount(textarea, options) {
    if (!textarea || textarea.__lixityEditor) return textarea.__lixityEditor;
    options = options || {};

    var wrap = document.createElement("div");
    wrap.className = "markdown-editor-wrap";
    textarea.parentNode.insertBefore(wrap, textarea);
    wrap.appendChild(textarea);
    textarea.classList.add("markdown-editor-area");

    // Toolbar
    var toolbar = document.createElement("div");
    toolbar.className = "markdown-editor-toolbar";
    toolbar.setAttribute("role", "toolbar");
    toolbar.setAttribute("aria-label", label("formatting", "Markdown formatting"));

    var tools = [
      { id: "bold", label: "Bold", icon: "bold", key: "B", action: function () { wrapSelection(textarea, "**", "**"); } },
      { id: "italic", label: "Italic", icon: "italic", key: "I", action: function () { wrapSelection(textarea, "*", "*"); } },
      { id: "heading", label: "Heading", icon: "heading", key: "H", action: function () { prefixLines(textarea, "### "); } },
      { id: "link", label: "Link", icon: "link", key: "K", action: function () { wrapSelection(textarea, "[", "](https://)"); } },
      { id: "wikilink", label: "Wikilink", icon: "book-open", action: function () { wrapSelection(textarea, "[[", "]]"); } },
      { id: "code", label: "Code", icon: "code", action: function () {
        var start = textarea.selectionStart, end = textarea.selectionEnd;
        if (textarea.value.slice(start, end).includes("\n")) {
          wrapSelection(textarea, "```\n", "\n```");
        } else {
          wrapSelection(textarea, "`", "`");
        }
      }},
      { id: "math", label: "Math", icon: "sigma", action: function () { wrapSelection(textarea, "$", "$"); } },
      { id: "bullet-list", label: "Bullet list", icon: "list", action: function () { prefixLines(textarea, "- "); } },
      { id: "numbered-list", label: "Numbered list", icon: "list-ordered", action: function () { prefixLines(textarea, "1. "); } },
      { id: "task-list", label: "Task list", icon: "check-square", action: function () { prefixLines(textarea, "- [ ] "); } },
      { id: "callout", label: "Callout", icon: "info", action: function () { prefixLines(textarea, "> [!NOTE]\n> "); } }
    ];
    function shortcuts(tool) {
      return tool.key ? "Control+" + tool.key + " Meta+" + tool.key : null;
    }

    var components = window.LixityComponents;
    if (components && typeof components.html === "function" && typeof components.mount === "function") {
      var html = components.html;
      components.mount(
        toolbar,
        tools.map(function (tool) {
          var localized = label(tool.id, tool.label);
          var iconMarkup = window.LixityIcons ? window.LixityIcons.svg(tool.icon, { size: 14 }) : localized.slice(0, 1);
          return html`
            <button
              key=${tool.id}
              type="button"
              class="editor-tool-btn"
              title=${localized}
              aria-label=${localized}
              aria-keyshortcuts=${shortcuts(tool)}
              onClick=${function (e) { e.preventDefault(); tool.action(); }}
              dangerouslySetInnerHTML=${{ __html: iconMarkup }}
            ></button>
          `;
        })
      );
    } else {
      tools.forEach(function (tool) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "editor-tool-btn";
        var localized = label(tool.id, tool.label);
        btn.title = localized;
        btn.setAttribute("aria-label", localized);
        if (tool.key) btn.setAttribute("aria-keyshortcuts", shortcuts(tool));
        if (window.LixityIcons) {
          btn.innerHTML = window.LixityIcons.svg(tool.icon, { size: 14 });
        } else {
          btn.textContent = localized.slice(0, 1);
        }
        btn.addEventListener("click", function (e) {
          e.preventDefault();
          tool.action();
        });
        toolbar.appendChild(btn);
      });
    }

    wrap.insertBefore(toolbar, textarea);

    // Footer with stats
    var footer = document.createElement("div");
    footer.className = "markdown-editor-footer";
    var stats = document.createElement("span");
    stats.className = "editor-stats";
    footer.appendChild(stats);
    wrap.appendChild(footer);

    function updateStats() {
      var text = textarea.value || "";
      var words = countWords(text);
      var chars = text.length;
      stats.textContent = label("stats", "{words} words · {chars} chars")
        .replace("{words}", String(words)).replace("{chars}", String(chars));
    }
    textarea.addEventListener("input", updateStats);
    updateStats();

    // Auto-closing brackets and smart list continuation
    var PAIRS = { "(": ")", "[": "]", "{": "}", "\"": "\"", "'": "'", "`": "`", "$": "$" };
    textarea.addEventListener("keydown", function (e) {
      if (e.defaultPrevented || e.isComposing) return;
      var start = textarea.selectionStart;
      var end = textarea.selectionEnd;
      var value = textarea.value;

      if (e.ctrlKey !== e.metaKey && !e.altKey && !e.shiftKey) {
        var tool = tools.find(function (candidate) { return candidate.key === e.key.toUpperCase(); });
        if (tool) {
          e.preventDefault();
          if (!e.repeat) tool.action();
          return;
        }
      }

      // Tab remains native focus navigation, including inside modal dialogs.

      // Auto-closing bracket wrapping or pair insertion
      if (PAIRS[e.key] && !e.ctrlKey && !e.metaKey && !e.altKey) {
        var closer = PAIRS[e.key];
        if (start !== end) {
          e.preventDefault();
          wrapSelection(textarea, e.key, closer);
          return;
        } else if (e.key === closer && value[start] === closer) {
          // Skip over closing char if already typed
          e.preventDefault();
          textarea.selectionStart = textarea.selectionEnd = start + 1;
          return;
        }
      }

      // Smart list continuation on Enter
      if (e.key === "Enter" && !e.shiftKey && !e.ctrlKey && !e.metaKey && !e.altKey) {
        var lineStart = value.lastIndexOf("\n", start - 1) + 1;
        var currentLine = value.slice(lineStart, start);
        var match = currentLine.match(/^(\s*)(- \[[ xX]\]|[-*+]|\d+\.)\s+/);
        if (match) {
          var prefix = match[0];
          // If the list item is empty (user hit Enter on empty item), exit list
          if (currentLine.trim() === match[0].trim()) {
            e.preventDefault();
            textarea.value = value.slice(0, lineStart) + value.slice(start);
            textarea.selectionStart = textarea.selectionEnd = lineStart;
            textarea.dispatchEvent(new Event("input", { bubbles: true }));
            return;
          }
          e.preventDefault();
          var nextPrefix = prefix;
          var numMatch = prefix.match(/^(\s*)(\d+)\.\s+/);
          if (numMatch) {
            nextPrefix = numMatch[1] + (Number(numMatch[2]) + 1) + ". ";
          } else if (prefix.includes("- [")) {
            nextPrefix = match[1] + "- [ ] ";
          }
          textarea.value = value.slice(0, start) + "\n" + nextPrefix + value.slice(end);
          textarea.selectionStart = textarea.selectionEnd = start + 1 + nextPrefix.length;
          textarea.dispatchEvent(new Event("input", { bubbles: true }));
          return;
        }
      }
    });

    var editor = {
      wrap: wrap,
      textarea: textarea,
      read: function () { return textarea.value; },
      write: function (val) { textarea.value = val; updateStats(); },
      focus: function () { textarea.focus({preventScroll: true}); }
    };
    textarea.__lixityEditor = editor;
    return editor;
  }

  window.LixityMarkdownEditor = {
    mount: mount
  };
})();

// Research workspace: revision dialogs, batch review and startup call.
// Split of the former research.js; _JS_FILES concatenates the parts in
// the original order, so load-time behaviour is unchanged.
// One revision dialog serves all authored research records. References are
// selected by name; the API preserves their exact IDs and pinned revisions.
var researchRevisionDialog = document.getElementById("modal-research-revision");
if (researchRevisionDialog) {
  var revisionForm = document.getElementById("research-revision-form");
  var revisionFieldsHost = document.getElementById("research-revision-fields");
  var revisionEditTab = document.getElementById("research-revision-edit-tab");
  var revisionTitle = document.getElementById("research-revision-title");
  var revisionTabs = revisionEditTab.parentElement;
  var revisionStageHelp = document.getElementById("research-revision-stage-help");
  var revisionStagePreview = document.getElementById("research-revision-stage-preview");
  var revisionStageProposal = document.getElementById("research-revision-stage-proposal");
  var revisionStageEdit = document.getElementById("research-revision-stage-edit");
  var revisionLinkHelp = document.getElementById("research-revision-link-help");
  var revisionDiscard = document.getElementById("research-revision-discard");
  var revisionHistoryTab = document.getElementById("research-revision-history-tab");
  var revisionHistoryPane = document.getElementById("research-revision-history");
  var revisionVersions = document.getElementById("research-revision-versions");
  var revisionHistoryList = document.getElementById("research-revision-history-list");
  var revisionHistoryDetail = document.getElementById("research-revision-history-detail");
  var revisionStatusHost = document.getElementById("research-revision-status");
  var revisionMeta = document.getElementById("research-revision-kind");
  var revisionUpdates = document.getElementById("research-revision-source-updates");
  var revisionCitationsWrap = document.getElementById("research-revision-citations-wrap");
  var revisionCitations = document.getElementById("research-revision-citations");
  var revisionReason = document.getElementById("research-revision-reason");
  var revisionSave = document.getElementById("research-revision-save");
  var revisionReload = document.getElementById("research-revision-reload");
  var revisionMerge = document.getElementById("research-revision-merge");
  var revisionMergeFields = document.getElementById("research-revision-merge-fields");
  var revisionMergeApply = document.getElementById("research-revision-merge-apply");
  var revisionBatchAdd = document.getElementById("research-revision-batch-add");
  var revisionBatchReview = document.getElementById("research-revision-batch-review");
  var revisionBatchDialog = document.getElementById("modal-research-revision-batch");
  var revisionBatchList = document.getElementById("research-revision-batch-list");
  var revisionBatchStatusHost = document.getElementById("research-revision-batch-status");
  var revisionBatchCheck = document.getElementById("research-revision-batch-check");
  var revisionBatchApply = document.getElementById("research-revision-batch-apply");
  var revisionBatch = {projectId: null, entries: [], preview: null, pending: false, request: 0};
  var revisionState = {kind: "", id: "", session: 0, request: 0, historyRequest: 0, historyListRequest: 0,
    current: null, initial: {}, dossierPins: {}, mode: "edit", historyLoaded: false, pending: false, loading: false, merge: null,
    section: null, sectionBase: null, sectionContent: null, historyInitialRevision: null, staged: false,
    historyView: null, historyEnvelope: null, historySelectionRevision: null, context: null};

  function revisionHasEdits() {
    if (!revisionState.current) return false;
    try { return Boolean(Object.keys(revisionChanges()).length || revisionReason.value.trim()); }
    catch (_) { return true; } // Invalid form values still belong to the author.
  }

  function revisionWithdrawalPending() {
    return Boolean(revisionHistoryDetail.querySelector('[data-dossier-withdraw][aria-busy="true"]'));
  }

  function canStageDossier(id) {
    return !revisionState.pending && !revisionWithdrawalPending() && (!researchRevisionDialog.open ||
      (!revisionState.loading && revisionState.kind === "dossier" && revisionState.id === id && revisionState.mode === "history" &&
       revisionState.historyView && revisionState.historyView.current && !revisionHasEdits()));
  }

  // The native reader is disposable; hiding its retained forms is not a save.
  // Read the existing revision state and form values, never a second draft copy.
  window.LixityResearchDrafts = {
    stageDossierBody: async function(id, prepare) {
      if (window.LixitySite.readOnly) return "unavailable";
      if (!canStageDossier(id)) return "busy";
      var session = revisionState.session;
      var data = await researchApiGet(revisionRecordEndpoint("dossier", id));
      if (revisionState.session !== session || !canStageDossier(id)) return "busy";
      if (!data.ok || !data.record) return "unavailable";
      var draft = prepare(data);
      if (!draft) return "stale";
      if (draft.blocked) return draft.blocked;
      if (draft.body === data.record.body) return "same";
      return await revisionOpen("dossier", id, "edit", null, null, null, {data: data, body: draft.body, preview: draft.preview})
        ? "staged" : "unavailable";
    },
    busy: function() {
      return revisionState.pending || revisionWithdrawalPending() || revisionBatch.pending ||
        Boolean(document.querySelector('#research-manager [data-pending="true"]'));
    },
    hasPendingWork: function() {
      if (this.busy() || revisionBatch.entries.length || researchEvidenceDraft) return true;
      if (revisionHasEdits()) return true;
      return Array.from(document.querySelectorAll('#research-manager input[id^="r-"], #research-manager textarea[id^="r-"], #research-manager select[id^="r-"]')).some(function(field) {
        if (field.disabled || ['hidden', 'button', 'submit'].includes(field.type)) return false;
        if (field.type === 'checkbox' || field.type === 'radio') return field.checked !== field.defaultChecked;
        if (field.tagName === 'SELECT') {
          var initial = Array.from(field.options).filter(function(option) { return option.defaultSelected; });
          if (!initial.length && !field.multiple && field.options.length) initial = [field.options[0]];
          return JSON.stringify(Array.from(field.selectedOptions).map(function(option) { return option.value; })) !==
            JSON.stringify(initial.map(function(option) { return option.value; }));
        }
        return field.value !== field.defaultValue;
      });
    },
    syncDesktopDirty: function() { syncResearchDesktopDirty(); }
  };
  var lastResearchDesktopDirty = false;
  function syncResearchDesktopDirty() {
    var next = Boolean(window.LixityResearchDrafts.hasPendingWork());
    if (window.LixityDesktopBridge && typeof window.LixityDesktopBridge.setDirtySource === "function") {
      window.LixityDesktopBridge.setDirtySource("research", next);
      lastResearchDesktopDirty = next;
    } else if (next !== lastResearchDesktopDirty && window.lixityDesktop &&
        typeof window.lixityDesktop.setDirtyState === "function") {
      lastResearchDesktopDirty = next;
      window.lixityDesktop.setDirtyState({source: "research", dirty: next}).catch(function() {
        lastResearchDesktopDirty = !next;
        window.LixityLog?.warn("Desktop research dirty state sync failed");
      });
    }
  }
  function scheduleResearchDesktopDirty() {
    queueMicrotask(syncResearchDesktopDirty);
  }
  ["input", "change"].forEach(function(eventName) {
    researchRevisionDialog.addEventListener(eventName, syncResearchDesktopDirty);
  });
  var researchManagerRoot = document.getElementById("research-manager");
  if (researchManagerRoot) {
    ["input", "change", "reset", "submit"].forEach(function(eventName) {
      researchManagerRoot.addEventListener(eventName, scheduleResearchDesktopDirty);
    });
    researchManagerRoot.addEventListener("click", scheduleResearchDesktopDirty);
  }
  window.addEventListener('beforeunload', function(event) {
    if (document.body.dataset.editorRevision && window.LixityResearchDrafts.hasPendingWork()) { event.preventDefault(); event.returnValue = ''; }
  });

  function revisionContextMatches(data) {
    var context = revisionState.context;
    return context && context.token === researchContextToken() &&
      (!context.projectId || context.projectId === researchSelectionProjectId) &&
      (!data.project_id || !context.projectId || data.project_id === context.projectId);
  }

  function revisionEditableSpecs() {
    return (revisionSpecs[revisionState.kind] || []).filter(function(spec) {
      return !(revisionState.section || revisionState.staged) || spec.name === "body";
    });
  }

  function revisionRecordEndpoint(kind, id, number) {
    return "research/record?kind=" + encodeURIComponent(kind) + "&id=" + encodeURIComponent(id) +
      (number ? "&revision=" + encodeURIComponent(number) : "");
  }

  function revisionSectionEndpoint(number) {
    return "research/dossiers?id=" + encodeURIComponent(revisionState.id) + "&revision=" + encodeURIComponent(number) +
      "&section=" + encodeURIComponent(revisionState.section);
  }

  function revisionViewedRecord(envelope, historical) {
    var record = envelope && envelope.record;
    return record ? {kind: revisionState.kind, title: researchRecordLabel(record, revisionState.kind), revision: record.revision,
      pinned: historical && revisionState.historyInitialRevision === record.revision,
      current: record.revision === envelope.latest_revision} : null;
  }

  function revisionShowMeta(envelope) {
    var record = envelope && envelope.record;
    revisionMeta.textContent = uiLabel("research_revision_kind_" + revisionState.kind) +
      (record ? " · " + uiFormat("research_revision_number", {revision: record.revision}) + " · " +
        uiLabel(record.revision === envelope.latest_revision ? "research_revision_current" : "research_revision_earlier") : "") +
      (revisionState.section ? " · " + uiFormat("research_section_editing", {section: revisionState.section}) : "");
    if (revisionState.staged && record) revisionMeta.textContent = record.title + " · " +
      uiFormat("research_revision_number", {revision: record.revision});
    // Only envelopes accepted by the viewer's context/session guards reach here.
    document.dispatchEvent(new CustomEvent("lixity:research-record-view", {
      detail: revisionViewedRecord(envelope, revisionState.mode === "history")}));
  }

  var revisionSpecs = {
    dossier: [
      {name: "title", label: "research_dossier_title", required: true},
      {name: "body", label: "research_dossier_body", readLabel: "research_read_notes", type: "textarea", required: true},
      {name: "geography", label: "geography_title", type: "geography"},
      {name: "tags", label: "research_tags", readLabel: "research_read_tags", type: "list"},
      {name: "evidence_ids", label: "research_passages", type: "references", reference: "passage"}
    ],
    claim: [
      {name: "title", label: "research_claim_title", readLabel: "research_read_title", required: true},
      {name: "statement", label: "research_claim_statement", readLabel: "research_read_statement", type: "textarea", required: true},
      {name: "confidence", label: "research_confidence_field", type: "select", options: [
        ["hypothetical", "research_confidence_hypothetical"], ["evidenced", "research_confidence_evidenced"], ["disputed", "research_confidence_disputed"]]},
      {name: "time_period", label: "research_claim_time", readLabel: "research_read_period"},
      {name: "place", label: "research_claim_place", readLabel: "research_read_place"},
      {name: "actors", label: "research_claim_actors", readLabel: "research_read_actors", type: "list"},
      {name: "dossier_id", label: "research_dossier", type: "reference", reference: "dossier"},
      {name: "dossier_revision", label: "research_revision_dossier_revision", type: "number"},
      {name: "tags", label: "research_tags", readLabel: "research_read_tags", type: "list"}
    ],
    evidence_link: [
      {name: "claim_id", label: "research_revision_kind_claim", type: "reference", reference: "claim", required: true},
      {name: "claim_revision", label: "research_revision_claim_revision", type: "number"},
      {name: "passage_id", label: "research_read_passage", type: "reference", reference: "passage", required: true},
      {name: "relation", label: "research_relation_field", type: "select", options: [
        ["supports", "research_relation_supports"], ["contradicts", "research_relation_contradicts"],
        ["qualifies", "research_relation_qualifies"], ["contextualizes", "research_relation_contextualizes"]]},
      {name: "rationale", label: "research_link_rationale", readLabel: "research_read_rationale", type: "textarea"},
      {name: "reviewer", label: "research_revision_reviewer", required: true}
    ],
    claim_relation: [
      {name: "from_claim_id", label: "research_relation_from", type: "reference", reference: "claim", required: true},
      {name: "from_claim_revision", label: "research_revision_from_claim_revision", type: "number"},
      {name: "to_claim_id", label: "research_relation_to", type: "reference", reference: "claim", required: true},
      {name: "to_claim_revision", label: "research_revision_to_claim_revision", type: "number"},
      {name: "relation", label: "research_relation_type", type: "select", options: [
        ["causes", "research_relation_causes"], ["precedes", "research_relation_precedes"]]},
      {name: "state", label: "research_relation_state", required: true, type: "select", options: [
        ["active", "research_relation_active"], ["retracted", "research_relation_retracted"]]},
      {name: "rationale", label: "research_link_rationale", readLabel: "research_read_rationale", type: "textarea"}
    ],
    decision: [
      {name: "title", label: "research_decision_title", readLabel: "research_read_title", required: true},
      {name: "rationale", label: "research_decision_rationale", readLabel: "research_read_rationale", type: "textarea", required: true},
      {name: "claim_id", label: "research_revision_kind_claim", type: "reference", reference: "claim"},
      {name: "claim_revision", label: "research_revision_claim_revision", type: "number"},
      {name: "deviation_from_fact", label: "research_deviation_checkbox", type: "checkbox"},
      {name: "impact_on_plot", label: "research_decision_plot", readLabel: "research_read_plot_impact", type: "textarea"},
      {name: "dossier_ids", label: "research_read_dossiers", type: "references", reference: "dossier"}
    ]
  };

  function revisionRefText(ref, pinned, kind, envelope) {
    if (!ref || !ref.id) return "";
    return pinned ? researchReferenceLabel(kind, ref, envelope) : ref.id;
  }

  function revisionFieldValue(record, name, pinned, envelope) {
    if (name === "geography") return record.geography || null;
    if (name === "evidence_ids") return (record.evidence_refs || []).map(function(ref) { return revisionRefText(ref, pinned, "passage", envelope); });
    if (name === "dossier_ids") return (record.dossier_refs || []).map(function(ref) { return revisionRefText(ref, pinned, "dossier", envelope); });
    if (name === "dossier_revisions") return Object.fromEntries((record.dossier_refs || []).map(function(ref) { return [ref.id, ref.revision]; }));
    if (name === "dossier_id") return revisionRefText(record.dossier_ref, pinned, "dossier", envelope);
    if (name === "dossier_revision") return record.dossier_ref ? record.dossier_ref.revision : "";
    if (name === "claim_id") return revisionRefText(record.claim_ref, pinned, "claim", envelope);
    if (name === "claim_revision") return record.claim_ref ? record.claim_ref.revision : "";
    if (name === "passage_id") return revisionRefText(record.passage_ref, pinned, "passage", envelope);
    for (var role of ["from", "to"]) {
      var ref = record[role + "_claim_ref"];
      if (name === role + "_claim_id") return revisionRefText(ref, pinned, "claim", envelope);
      if (name === role + "_claim_revision") return ref ? ref.revision : "";
    }
    if (["time_period", "place", "actors"].includes(name)) {
      var scoped = (record.scope || {})[name];
      return scoped === null || scoped === undefined ? (name === "actors" ? [] : "") : scoped;
    }
    return record[name] === null || record[name] === undefined ? "" : record[name];
  }

  function revisionStatus(message, error) {
    window.LixityComponents.setStatus(revisionStatusHost, message, error ? "err" : "");
    revisionStatusHost.hidden = !message;
  }

  function revisionNotices(envelope) {
    revisionUpdates.replaceChildren();
    var updates = (envelope && envelope.source_updates) || [];
    var references = (envelope && envelope.reference_updates) || [];
    var scopedCitations = envelope && envelope.citation_scope === "current_links_to_pinned_claim_revision" &&
      envelope.citations && envelope.citations.length;
    var relationEndpoints = envelope && revisionState.mode === "edit" &&
      revisionState.kind === "claim_relation" && envelope.from_claim && envelope.to_claim;
    revisionUpdates.hidden = !updates.length && !references.length && !scopedCitations && !relationEndpoints;
    if (revisionUpdates.hidden) return;
    if (updates.length) {
      var note = document.createElement("p");
      note.textContent = uiLabel("research_revision_newer_source");
      var list = document.createElement("ul");
      updates.forEach(function(update) {
        var item = document.createElement("li");
        item.textContent = uiFormat("research_revision_source_versions", {
          source: researchRecordLabel({title:update.source_title}, "source"),
          cited: update.cited_sequence || "?", latest: update.latest_sequence || "?"
        });
        list.appendChild(item);
      });
      revisionUpdates.append(note, list);
    }
    if (relationEndpoints) {
      ["from", "to"].forEach(function(role) {
        var endpoint = envelope[role + "_claim"], note = document.createElement("p");
        note.textContent = uiLabel("research_relation_" + role) + ": " + endpoint.title + " · " +
          uiFormat("research_revision_number", {revision: endpoint.revision});
        revisionUpdates.appendChild(note);
      });
    }
    references.forEach(function(ref) {
      var note = document.createElement("p");
      note.textContent = uiFormat("research_revision_reference_update", {
        kind: uiLabel("research_revision_kind_" + ref.kind),
        pinned: ref.pinned_revision, latest: ref.latest_revision
      });
      revisionUpdates.appendChild(note);
    });
    if (scopedCitations) {
      var scopeNote = document.createElement("p");
      scopeNote.textContent = uiLabel("research_revision_citation_scope");
      revisionUpdates.appendChild(scopeNote);
    }
  }

  function revisionShowCitations(citations) {
    revisionCitationsWrap.hidden = !citations || !citations.length;
    revisionCitations.innerHTML = (citations || []).map(function(cite) {
      return researchCitationHtml(cite, false);
    }).join("");
  }

  function revisionSetReferenceSelection(field, value) {
    var values = Array.isArray(value) ? value : value ? [value] : [];
    values.forEach(function(id) {
      if (!Array.from(field.options).some(function(option) { return option.value === id; })) {
        field.add(new Option(researchReferenceLabel(field.dataset.referenceKind, {id:id}, revisionState.current), id));
      }
    });
    // Keep the original reference order when an untouched multi-select is saved.
    values.slice().reverse().forEach(function(id) {
      var option = Array.from(field.options).find(function(item) { return item.value === id; });
      if (field.multiple && option) field.prepend(option);
    });
    Array.from(field.options).forEach(function(option) { option.selected = values.includes(option.value); });
    if (!field.multiple && !values.length) field.value = "";
  }

  function revisionReferenceSelect(field, spec, value) {
    field.dataset.referenceKind = spec.reference;
    field.multiple = spec.type === "references";
    if (field.multiple) field.size = 4;
    else field.add(new Option(uiLabel("research_reference_none"), ""));
    field.dataset.help = uiLabel("research_reference_choices_help");
    var choices = researchReferenceChoices(spec.reference, revisionState.current);
    var known = new Set();
    choices.forEach(function(record) {
      if (known.has(record.id)) return;
      known.add(record.id);
      var text = spec.reference === "claim" ? researchClaimChoiceLabel(record) : spec.reference === "passage" ?
        researchPassageLabel(record) : researchRecordLabel(record, spec.reference);
      field.add(new Option(text, record.id));
    });
    revisionSetReferenceSelection(field, value);
    // Missing metadata or identical authored names remain distinguishable in
    // this list without treating a display ordinal as persistent identity.
    disambiguateResearchOptions(field);
  }

  function revisionBuildFields(record) {
    revisionFieldsHost.replaceChildren();
    revisionState.merge = null;
    revisionMerge.hidden = true;
    revisionState.initial = {};
    revisionState.dossierPins = revisionFieldValue(record, "dossier_revisions", false);
    var options = document.createElement("details");
    options.className = "research-details";
    options.id = "research-revision-options";
    var summary = document.createElement("summary");
    summary.textContent = uiLabel("optional_details");
    options.appendChild(summary);
    revisionEditableSpecs().forEach(function(spec) {
      var raw = revisionState.section && spec.name === "body" ? revisionState.sectionContent : revisionFieldValue(record, spec.name, false);
      var value = Array.isArray(raw) ? raw.slice() : raw;
      revisionState.initial[spec.name] = value;
      if (revisionState.kind === "dossier" && spec.name === "tags") value = researchDossierDisplayTags(value);
      var id = "research-revision-field-" + spec.name;
      var group = document.createElement("div");
      group.className = "form-group";
      var field;
      if (spec.type === "geography") {
        field = window.LixityDossierGeography.mount(group, id, value);
        revisionState.initial[spec.name] = field._geographyEditor.read();
      } else if (spec.type === "checkbox") {
        var checkLabel = document.createElement("label");
        checkLabel.className = "form-checkbox";
        field = document.createElement("input");
        field.type = "checkbox";
        field.checked = Boolean(value);
        var checkText = document.createElement("span");
        checkText.textContent = uiLabel(spec.label);
        checkLabel.append(field, checkText);
        group.appendChild(checkLabel);
      } else {
        var label = document.createElement("label");
        label.className = "form-label";
        label.htmlFor = id;
        label.textContent = uiLabel(spec.label);
        group.appendChild(label);
        field = spec.type === "textarea" ? document.createElement("textarea") :
          ["select", "reference", "references"].includes(spec.type) ? document.createElement("select") : document.createElement("input");
        field.className = "ctl";
        if (spec.type === "textarea") field.rows = spec.name === "body" ? 8 : 3;
        if (spec.reference) revisionReferenceSelect(field, spec, value);
        else if (spec.type === "select") {
          (spec.options || []).forEach(function(option) {
            var item = document.createElement("option");
            item.value = option[0];
            item.textContent = uiLabel(option[1]);
            field.appendChild(item);
          });
        } else if (field.tagName === "INPUT") {
          field.type = spec.type === "number" ? "number" : "text";
          if (spec.type === "number") { field.min = "1"; field.step = "1"; }
        }
        if (!spec.reference) field.value = Array.isArray(value) ? value.join(", ") : String(value || "");
        field.required = Boolean(spec.required);
        group.appendChild(field);
        if (revisionState.kind === "claim_relation" && spec.name === "relation") {
          var archiveSchema = document.getElementById("r-relation-form").dataset.archiveSchema;
          if (Number(archiveSchema || String(record.schema_version).split("/").pop()) < 10) {
            var notice = document.createElement("p");
            notice.className = "ctl-note";
            notice.id = id + "-compatibility";
            notice.textContent = uiLabel("research_relation_story_compatibility");
            notice.hidden = field.value !== "precedes";
            field.addEventListener("change", function() { notice.hidden = field.value !== "precedes"; });
            group.appendChild(notice);
          }
        }
        if (spec.type === "textarea" && spec.name === "body" && window.LixityMarkdownEditor) {
          window.LixityMarkdownEditor.mount(field);
        }
      }
      field.id = id;
      field.name = spec.name;
      var optional = !spec.required && spec.type !== "geography" && !["confidence", "relation"].includes(spec.name);
      if (optional) options.appendChild(group);
      else revisionFieldsHost.appendChild(group);
    });
    if (options.children.length > 1) revisionFieldsHost.appendChild(options);
    ["claim", "dossier", "from_claim", "to_claim"].forEach(function(kind) {
      var idField = document.getElementById("research-revision-field-" + kind + "_id");
      var revisionField = document.getElementById("research-revision-field-" + kind + "_revision");
      if (idField && revisionField) idField.addEventListener("input", function() {
        if (idField.value.trim() !== revisionState.initial[kind + "_id"]) revisionField.value = "";
      });
    });
    revisionReason.value = revisionState.staged ? uiLabel("research_dossier_draft_revision_reason") : "";
    revisionForm.querySelectorAll('input[name="research_revision_change_kind"]').forEach(function(input) {
      input.checked = revisionState.staged && input.value === "supersession";
    });
    revisionReload.hidden = true;
    revisionUpdateQueueControls();
  }

  function revisionReadOnly(envelope) {
    var record = envelope.record || {};
    var fields = revisionSpecs[revisionState.kind] || [];
    var dossier = revisionState.kind === "dossier";
    var imageContext = dossier ? Object.assign({}, envelope, record, {
      image_editable: !window.LixitySite.readOnly && record.revision === envelope.latest_revision &&
        !revisionState.historyInitialRevision && !envelope.availability,
    }) : envelope;
    var dossierBody = dossier ? researchDossierDetailHtml(imageContext, !imageContext.image_editable, {
      recordView: true, allowWithdraw: !revisionHasEdits()
    }) : "";
    var rows = fields.map(function(spec) {
      // Readable reference names already include their exact pin in reading mode.
      // Keep the separate numeric controls exclusively in the edit form.
      if (["dossier_revision", "claim_revision", "from_claim_revision", "to_claim_revision"].includes(spec.name)) return "";
      var value = revisionFieldValue(record, spec.name, true, envelope);
      if (dossier && ["title", "body", "geography"].includes(spec.name)) return "";
      if (dossier && spec.name === "tags") value = researchDossierDisplayTags(value);
      if (!spec.required && (value === null || value === undefined ||
          typeof value === "string" && !value.trim() || Array.isArray(value) && !value.length)) return "";
      if (Array.isArray(value)) value = value.join(", ");
      if (spec.type === "select") {
        var option = spec.options.find(function(item) {return item[0] === value;});
        if (option) value = uiLabel(option[1]);
      }
      if (spec.type === "checkbox") value = uiLabel(value ? "research_value_yes" : "research_value_no");
      if (revisionState.kind === "claim_relation" && spec.reference === "claim") {
        var endpoint = envelope[spec.name.startsWith("from") ? "from_claim" : "to_claim"];
        if (endpoint) value = endpoint.title + (endpoint.time_period ? " · " + endpoint.time_period : "") +
          " · " + uiFormat("research_revision_number", {revision: endpoint.revision});
      }
      var valHtml = spec.type === "geography" ? window.LixityDossierGeography.html(value, envelope.geography_summary) : spec.name === "body" && value ?
        researchDossierBodyHtml(value, envelope) :
        escapeHtml(String(value === null || value === undefined || value === "" ? "—" : value));
      if (spec.name === "confidence" && revisionState.kind === "claim") {
        valHtml = escapeHtml(researchClaimAssessment(record.confidence, envelope.evidence_counts, false));
      }
      if (spec.name === "dossier_id" && record.dossier_ref) {
        valHtml = '<button type="button" class="ctl" data-research-history="dossier" data-record-id="' +
          escapeHtml(record.dossier_ref.id) + '" data-record-revision="' + Number(record.dossier_ref.revision) + '">' + valHtml + '</button>';
      }
      return '<dt>' + escapeHtml(uiLabel(spec.readLabel || spec.label)) + '</dt><dd>' + valHtml + '</dd>';
    }).join("");
    var change = record.change;
    var changeText = change ? uiLabel("research_revision_" + change.change_kind) + ": " + change.reason : uiLabel("research_revision_original");
    var provenance = [escapeHtml(changeText)];
    if (record.created_at) {
      var timestamp = String(record.created_at);
      provenance.push(Number.isFinite(new Date(timestamp).getTime()) ?
        '<span title="' + escapeHtml(timestamp) + '">' + researchEditorialTime(timestamp) + '</span>' : escapeHtml(timestamp));
    }
    if (record.created_by) provenance.push(escapeHtml(record.created_by));
    var manuscriptRoute = revisionState.kind === "claim" && window.LixityManuscriptLinks && typeof window.LixityManuscriptLinks.review === "function" ?
      '<p><button type="button" class="ctl" data-manuscript-links-claim="' + escapeHtml(record.id) +
        '" data-record-revision="' + Number(record.revision) + '">' + escapeHtml(uiLabel("manuscript_link_review")) + '</button></p>' : '';
    return '<div class="research-revision-history-detail' + (dossier ? " research-revision-dossier-detail" : "") + '">' +
      (dossier ? '<article class="research-revision-dossier"><h2 class="research-revision-dossier-title">' +
        escapeHtml(record.title || "") + '</h2>' + dossierBody + '</article>' : "") +
      (rows ? '<dl class="research-revision-readonly">' + rows + '</dl>' : "") +
      '<p class="ctl-note research-revision-provenance">' + provenance.join(" · ") + '</p>' +
      manuscriptRoute +
      (dossier ? "" : '<h4>' + escapeHtml(uiLabel("research_citations")) + '</h4>' +
      ((envelope.citations || []).length ? envelope.citations.map(function(cite) { return researchCitationHtml(cite, false); }).join("") :
        '<p class="ctl-note">' + escapeHtml(uiLabel("research_revision_no_citations")) + '</p>')) +
      '</div>';
  }

  function revisionSetTab(mode) {
    if (window.LixitySite.readOnly) mode = "history";
    else if (revisionState.staged) mode = "edit";
    revisionState.mode = mode;
    var editing = mode === "edit";
    revisionForm.hidden = !editing;
    revisionHistoryPane.hidden = editing;
    revisionEditTab.classList.toggle("active", editing);
    revisionHistoryTab.classList.toggle("active", !editing);
    revisionEditTab.setAttribute("aria-selected", String(editing));
    revisionHistoryTab.setAttribute("aria-selected", String(!editing));
    revisionEditTab.tabIndex = editing ? 0 : -1;
    revisionHistoryTab.tabIndex = editing ? -1 : 0;
    if (editing && revisionState.current) {
      if (revisionState.current.record.revision < revisionState.current.latest_revision) {
        revisionLoadCurrent(true);
        return;
      }
      revisionShowMeta(revisionState.current);
      revisionNotices(revisionState.current);
      revisionShowCitations(revisionState.current.citations);
    }
    revisionPending(revisionState.pending);
    if (!editing && revisionState.current) {
      var selected = revisionState.historySelectionRevision || revisionState.historyInitialRevision || revisionState.current.record.revision;
      var viewed = revisionState.historyEnvelope;
      if (!revisionContextMatches(revisionState.current) || viewed && !revisionContextMatches(viewed)) {
        revisionShowMeta(null);
        revisionHistoryDetail.textContent = uiLabel("research_revision_conflict");
      } else {
        if (viewed && viewed.record.revision === selected) {
          revisionShowMeta(viewed);
          revisionNotices(viewed);
          revisionShowCitations(viewed.citations);
          var withdraw = revisionHistoryDetail.querySelector("[data-dossier-withdraw]");
          if (withdraw) withdraw.hidden = revisionHasEdits();
        } else if (selected === revisionState.current.record.revision) revisionShowReadOnly(revisionState.current);
        else revisionLoadHistorical(selected);
        if (revisionVersions.open && !revisionState.historyLoaded) revisionLoadHistory();
      }
    }
  }

  async function revisionLoadHistory() {
    var request = ++revisionState.historyListRequest;
    var session = revisionState.session;
    revisionHistoryList.textContent = uiLabel("research_revision_loading");
    var data = await researchApiGet("research/history?kind=" + encodeURIComponent(revisionState.kind) +
      "&id=" + encodeURIComponent(revisionState.id));
    if (session !== revisionState.session || request !== revisionState.historyListRequest || !researchRevisionDialog.open || !revisionContextMatches(data)) return;
    if (!data.ok || (revisionState.current && data.project_id !== revisionState.current.project_id)) {
      revisionHistoryList.textContent = uiFormat("research_revision_load_failed", {reason: data.message || uiLabel("wizard_unknown_error")});
      return;
    }
    revisionState.historyLoaded = true;
    revisionHistoryList.replaceChildren();
    if (!data.revisions || !data.revisions.length) {
      revisionHistoryList.textContent = uiLabel("research_revision_history_empty");
      return;
    }
    data.revisions.forEach(function(item) {
      var row = document.createElement("li");
      var button = document.createElement("button");
      button.type = "button";
      button.className = "ctl";
      button.dataset.researchRevision = String(item.revision);
      button.setAttribute("aria-current", String(Boolean(revisionState.historyEnvelope && revisionState.historyEnvelope.record.revision === item.revision)));
      button.setAttribute("aria-description", item.change ? uiLabel("research_revision_" + item.change.change_kind) : uiLabel("research_revision_original"));
      button.textContent = uiFormat("research_revision_number", {revision: item.revision}) +
        (item.revision === data.latest_revision ? " · " + uiLabel("research_revision_current") : "");
      row.appendChild(button);
      revisionHistoryList.appendChild(row);
    });
  }

  function revisionShowReadOnly(data) {
    revisionHistoryDetail.innerHTML = revisionReadOnly(data);
    revisionState.historyEnvelope = data;
    revisionState.historyView = revisionViewedRecord(data, true);
    if (revisionState.kind === "dossier") {
      enhanceResearchDossierClaims(revisionHistoryDetail, Object.assign({}, data, data.record), function() {
        return revisionState.historyEnvelope === data && researchRevisionDialog.open;
      });
    }
    revisionHistoryList.querySelectorAll("button[data-research-revision]").forEach(function(button) {
      button.setAttribute("aria-current", String(Number(button.dataset.researchRevision) === data.record.revision));
    });
    if (revisionState.mode === "history") {
      revisionShowMeta(data);
      revisionNotices(data);
      revisionShowCitations(data.citations);
    }

    document.addEventListener("lixity:dossier-image-saved", async function(event) {
      var accepted = event.detail;
      if (!researchRevisionDialog.open || revisionState.kind !== "dossier" || revisionState.mode !== "history" ||
          revisionState.historyInitialRevision || !accepted || !accepted.record ||
          accepted.record.id !== revisionState.id) return;
      var session = revisionState.session, request = ++revisionState.historyRequest;
      var data = await researchApiGet("research/record?kind=dossier&id=" + encodeURIComponent(revisionState.id));
      if (session !== revisionState.session || request !== revisionState.historyRequest ||
          !researchRevisionDialog.open || revisionState.mode !== "history" || !revisionContextMatches(data)) return;
      if (!data.ok || !data.record) {
        revisionStatus(uiLabel("image_unavailable"), true);
        return;
      }
      revisionShowReadOnly(data);
      revisionState.historyLoaded = false;
      revisionHistoryList.replaceChildren();
      revisionHistoryTab.focus();
    });
  }

  async function revisionLoadHistorical(number) {
    var request = ++revisionState.historyRequest;
    var session = revisionState.session;
    revisionState.historyView = null;
    revisionState.historyEnvelope = null;
    revisionHistoryDetail.textContent = uiLabel("research_revision_loading");
    if (revisionState.mode === "history") revisionShowMeta(null);
    revisionHistoryList.querySelectorAll("button[data-research-revision]").forEach(function(button) {
      button.setAttribute("aria-current", String(Number(button.dataset.researchRevision) === Number(number)));
    });
    var data = await researchApiGet(revisionRecordEndpoint(revisionState.kind, revisionState.id, number));
    if (session !== revisionState.session || request !== revisionState.historyRequest || !researchRevisionDialog.open || !revisionContextMatches(data)) return;
    if (!data.ok || !revisionState.current || data.project_id !== revisionState.current.project_id) {
      revisionHistoryDetail.textContent = uiFormat("research_revision_load_failed", {reason: data.message || uiLabel("wizard_unknown_error")});
      return;
    }
    revisionShowReadOnly(data);
  }

  async function revisionLoadCurrent(replaceDraft, accepted) {
    var request = ++revisionState.request;
    var session = revisionState.session;
    revisionState.loading = true;
    document.dispatchEvent(new CustomEvent("lixity:research-record-view", {detail: null}));
    revisionPending(revisionState.pending);
    revisionStatus(uiLabel("research_revision_loading"), false);
    try {
      var number = revisionState.section ? revisionState.sectionBase :
        revisionState.mode === "history" ? revisionState.historyInitialRevision : null;
      var data = accepted || await researchApiGet(revisionRecordEndpoint(revisionState.kind, revisionState.id, number));
      if (session !== revisionState.session || request !== revisionState.request || !researchRevisionDialog.open || !revisionContextMatches(data)) return;
      if (!data.ok || !data.record || !data.snapshot || !data.project_id) {
        revisionStatus(uiFormat("research_revision_load_failed", {reason: data.message || uiLabel("wizard_unknown_error")}), true);
        revisionReload.hidden = false;
        return;
      }
      if (revisionState.section) {
        var sectionData = await researchApiGet(revisionSectionEndpoint(data.record.revision));
        if (session !== revisionState.session || request !== revisionState.request || !researchRevisionDialog.open || !revisionContextMatches(sectionData)) return;
        if (!sectionData.ok || sectionData.project_id !== data.project_id) {
          revisionStatus(uiFormat("research_revision_load_failed", {reason: sectionData.message || uiLabel("wizard_unknown_error")}), true);
          revisionReload.hidden = false;
          return;
        }
        revisionState.sectionBase = data.record.revision;
        revisionState.sectionContent = sectionData.content;
      }
      revisionState.current = data;
      if (revisionState.mode !== "history") revisionShowMeta(data);
      if (replaceDraft) {
        revisionBuildFields(data.record);
        revisionState.historyRequest++;
        revisionState.historyListRequest++;
        revisionState.historyLoaded = false;
        revisionState.historyEnvelope = null;
        revisionHistoryList.replaceChildren();
        revisionHistoryDetail.replaceChildren();
      }
      revisionNotices(data);
      revisionShowCitations(data.citations);
      revisionStatus("", false);
      if (revisionState.mode === "history") revisionSetTab("history");
    } finally {
      if (session === revisionState.session && request === revisionState.request) {
        revisionState.loading = false;
        revisionPending(revisionState.pending);
      }
    }
  }

  function revisionChanges() {
    var changes = {};
    revisionEditableSpecs().forEach(function(spec) {
      var input = document.getElementById("research-revision-field-" + spec.name);
      var value = spec.type === "geography" ? input._geographyEditor.read() : spec.type === "checkbox" ? input.checked : spec.type === "references" ?
        Array.from(input.selectedOptions).map(function(option) { return option.value; }) : spec.type === "list" ?
        input.value.split(",").map(function(item) { return item.trim(); }).filter(Boolean) :
        spec.type === "number" ? (input.value ? Number(input.value) : "") :
        spec.type === "textarea" ? input.value : input.value.trim();
      var before = revisionState.initial[spec.name];
      if (spec.type === "number" && value === "") return;
      if (revisionState.kind === "dossier" && spec.name === "tags" && Array.isArray(before)) {
        var visibleBefore = researchDossierDisplayTags(before);
        if (JSON.stringify(value) === JSON.stringify(visibleBefore)) return;
        value = value.concat(before.filter(function(tag) { return !visibleBefore.includes(tag) && !value.includes(tag); }));
      }
      if (JSON.stringify(value) !== JSON.stringify(before)) {
        changes[spec.name] = value === "" && !spec.required && !revisionState.section ? null : value;
      }
    });
    ["claim", "dossier", "from_claim", "to_claim"].forEach(function(kind) {
      if (!Object.prototype.hasOwnProperty.call(changes, kind + "_id") || !changes[kind + "_id"]) return;
      var pin = document.getElementById("research-revision-field-" + kind + "_revision");
      if (pin && pin.value) changes[kind + "_revision"] = Number(pin.value);
    });
    if (revisionState.kind === "decision") {
      var ids = Array.from(revisionFieldsHost.querySelector('[name="dossier_ids"]').selectedOptions).map(function(option) { return option.value; });
      var pins = {};
      ids.forEach(function(id) { if (revisionState.dossierPins[id]) pins[id] = revisionState.dossierPins[id]; });
      var initialPins = revisionFieldValue(revisionState.current.record, "dossier_revisions", false);
      if (Object.prototype.hasOwnProperty.call(changes, "dossier_ids") || Object.keys(pins).some(function(id) { return pins[id] !== initialPins[id]; })) {
        changes.dossier_ids = ids;
        changes.dossier_revisions = pins;
      }
    }
    return changes;
  }

  function revisionDraft() {
    var choice = revisionForm.querySelector('input[name="research_revision_change_kind"]:checked');
    if (!choice || !revisionReason.value.trim()) {
      revisionStatus(uiLabel("research_revision_reason_required"), true);
      if (!choice) revisionForm.querySelector('input[name="research_revision_change_kind"]').focus();
      else revisionReason.focus();
      return null;
    }
    if (!revisionForm.reportValidity()) return null;
    var changes;
    try { changes = revisionChanges(); }
    catch (error) { revisionStatus(error.message || uiLabel("geography_invalid"), true); return null; }
    if (!Object.keys(changes).length) {
      revisionStatus(uiLabel("research_revision_no_changes"), true);
      return null;
    }
    return {kind: revisionState.kind, id: revisionState.id, expected_revision: revisionState.current.record.revision,
      changes: changes, change_kind: choice.value, reason: revisionReason.value.trim()};
  }

  function revisionFillDraft(envelope, changes, reason, changeKind) {
    revisionState.current = envelope;
    revisionBuildFields(envelope.record);
    Object.keys(changes).forEach(function(name) {
      if (name === "dossier_revisions") {
        Object.assign(revisionState.dossierPins, changes[name]);
        return;
      }
      var field = document.getElementById("research-revision-field-" + name);
      if (!field) return;
      var value = changes[name];
      if (revisionState.kind === "dossier" && name === "tags") value = researchDossierDisplayTags(value);
      if (field._geographyEditor) field._geographyEditor.set(value);
      else if (field.dataset.referenceKind) revisionSetReferenceSelection(field, value);
      else if (field.type === "checkbox") field.checked = Boolean(value);
      else field.value = Array.isArray(value) ? value.join(", ") : value === null ? "" : String(value);
    });
    revisionReason.value = reason;
    revisionForm.querySelectorAll('input[name="research_revision_change_kind"]').forEach(function(input) { input.checked = input.value === changeKind; });
    revisionState.historyRequest++;
    revisionState.historyListRequest++;
    revisionState.historyLoaded = false;
    revisionState.historyEnvelope = null;
    revisionNotices(envelope);
    revisionShowCitations(envelope.citations);
    revisionShowMeta(envelope);
  }

  function revisionEditBlocked() {
    return revisionState.loading || (!revisionState.section && revisionState.current &&
      revisionState.current.record.revision < revisionState.current.latest_revision);
  }

  function revisionPending(pending) {
    revisionState.pending = pending;
    var fieldsPending = pending || revisionEditBlocked();
    revisionForm.setAttribute("aria-busy", String(pending || revisionState.loading));
    revisionFieldsHost.querySelectorAll("input, textarea, select, button").forEach(function(input) { input.disabled = fieldsPending; });
    revisionForm.querySelectorAll('input[name="research_revision_change_kind"]').forEach(function(input) { input.disabled = fieldsPending; });
    revisionReason.disabled = fieldsPending;
    revisionStageEdit.disabled = fieldsPending || !revisionState.current;
    revisionSave.disabled = fieldsPending || !revisionState.current || Boolean(revisionState.merge);
    revisionBatchAdd.disabled = fieldsPending || !revisionState.current || Boolean(revisionState.merge);
    revisionBatchAdd.hidden = Boolean(revisionState.section || revisionState.staged);
    revisionReload.disabled = pending || revisionState.loading;
    revisionEditTab.disabled = pending;
    revisionHistoryTab.disabled = pending;
    researchRevisionDialog.querySelectorAll("[data-close-modal]").forEach(function(button) { button.disabled = pending; });
    revisionMerge.querySelectorAll("input").forEach(function(input) { input.disabled = pending; });
    revisionMergeApply.disabled = pending || !revisionState.merge ||
      revisionState.merge.preview.conflicts.some(function(item) { return !revisionState.merge.resolutions[item.field]; });
    syncResearchDesktopDirty();
  }

  function revisionMergeValue(value, name, kind, envelope) {
    envelope = envelope || revisionState.current;
    if ((kind || revisionState.kind) === "dossier" && name === "tags") value = researchDossierDisplayTags(value);
    if (name === "dossier_revisions" && value && typeof value === "object") {
      return Object.entries(value).map(function(pair) {
        return researchReferenceLabel("dossier", {id:pair[0], revision:pair[1]}, envelope);
      }).join("\n") || "—";
    }
    var spec = (revisionSpecs[kind || revisionState.kind] || []).find(function(item) { return item.name === name; });
    if (spec && spec.reference) {
      return (Array.isArray(value) ? value : value ? [value] : []).map(function(id) {
        return researchReferenceLabel(spec.reference, {id:id}, envelope);
      }).join("\n") || "—";
    }
    return value === null || value === undefined ? "—" : typeof value === "string" ? value : JSON.stringify(value, null, 2);
  }

  function revisionMergeLabel(name, kind) {
    if (name === "dossier_revisions") return uiLabel("research_revision_dossier_pins");
    var spec = (revisionSpecs[kind || revisionState.kind] || []).find(function(item) { return item.name === name; });
    return spec ? uiLabel(spec.label) : name;
  }

  function revisionRenderMerge() {
    var merge = revisionState.merge;
    revisionMergeFields.replaceChildren();
    var changed = Object.keys(merge.preview.changes);
    if (changed.length) {
      var heading = document.createElement("p");
      heading.textContent = uiLabel("research_revision_merge_changes");
      var list = document.createElement("dl");
      changed.forEach(function(name) {
        var term = document.createElement("dt"), value = document.createElement("dd");
        term.textContent = revisionMergeLabel(name);
        value.textContent = revisionMergeValue(revisionState.section && name === "body" ? merge.draft.body : merge.preview.changes[name], name);
        list.append(term, value);
      });
      revisionMergeFields.append(heading, list);
    }
    if (revisionState.section) {
      var sectionNote = document.createElement("p");
      sectionNote.className = "ctl-note";
      sectionNote.textContent = uiLabel("research_section_preserved");
      revisionMergeFields.appendChild(sectionNote);
    }
    merge.preview.conflicts.forEach(function(conflict) {
      var group = document.createElement("fieldset"), legend = document.createElement("legend");
      legend.textContent = revisionMergeLabel(conflict.field);
      group.appendChild(legend);
      var base = document.createElement("p");
      base.textContent = uiLabel("research_revision_merge_base") + ": " + revisionMergeValue(conflict.base, conflict.field);
      group.appendChild(base);
      ["current", "mine"].forEach(function(choice) {
        var label = document.createElement("label"), input = document.createElement("input");
        var title = document.createElement("span"), value = document.createElement("pre");
        input.type = "radio";
        input.name = "research-merge-" + conflict.field;
        input.value = choice;
        input.checked = merge.resolutions[conflict.field] === choice;
        title.textContent = " " + uiLabel("research_revision_merge_" + choice);
        value.textContent = revisionMergeValue(conflict[choice], conflict.field);
        input.addEventListener("change", function() {
          merge.resolutions[conflict.field] = choice;
          revisionPending(false);
        });
        label.append(input, title, value);
        group.appendChild(label);
      });
      revisionMergeFields.appendChild(group);
    });
    revisionMerge.hidden = false;
    revisionPending(revisionState.pending);
  }

  async function revisionPrepareMerge(changes, resolutions, applying) {
    var session = revisionState.session;
    var reviewedCurrent = applying && revisionState.merge ? revisionState.merge.preview.current : null;
    var baseRevision = revisionState.merge ? revisionState.merge.baseRevision : revisionState.current.record.revision;
    var response = await window.LixityComponents.request(window.LixitySite.endpoint("research-record-prepare"), {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify(researchBoundPayload(Object.assign({kind: revisionState.kind, id: revisionState.id,
        base_revision: baseRevision, changes: changes, resolutions: resolutions || {}},
        revisionState.section ? {section: revisionState.section} : {})))
    });
    var preview = await response.json();
    if (session !== revisionState.session || !researchRevisionDialog.open) return;
    // Choices belong to the exact preview shown to the author. A fresh HEAD
    // needs a new unresolved review, including when old conflicts disappeared.
    if (applying && (response.status === 400 || (response.ok && preview.ok && preview.current &&
        (!reviewedCurrent || preview.current.snapshot !== reviewedCurrent.snapshot ||
         preview.current.record.revision !== reviewedCurrent.record.revision)))) {
      await revisionPrepareMerge(changes, {}, false);
      if (session === revisionState.session && researchRevisionDialog.open) {
        revisionStatus(uiLabel("research_revision_conflict"), true);
      }
      return;
    }
    if (!response.ok || !preview.ok || !preview.current || preview.current.project_id !== revisionState.current.project_id) {
      revisionStatus(uiFormat("research_revision_load_failed", {reason: preview.message || uiLabel("wizard_unknown_error")}), true);
      return;
    }
    revisionState.merge = {baseRevision: baseRevision, draft: changes, resolutions: resolutions || {}, preview: preview};
    if (!applying || !preview.ready) {
      revisionRenderMerge();
      revisionMerge.scrollIntoView({block: "nearest"});
      return;
    }
    var reason = revisionReason.value;
    var choice = revisionForm.querySelector('input[name="research_revision_change_kind"]:checked');
    var changeKind = choice ? choice.value : "";
    if (revisionState.section) {
      var selected = await researchApiGet(revisionSectionEndpoint(preview.current.record.revision));
      if (session !== revisionState.session || !researchRevisionDialog.open) return;
      if (!selected.ok || selected.project_id !== revisionState.current.project_id) {
        revisionStatus(uiFormat("research_revision_load_failed", {reason: selected.message || uiLabel("wizard_unknown_error")}), true);
        return;
      }
      revisionState.sectionBase = preview.current.record.revision;
      revisionState.sectionContent = selected.content;
      revisionFillDraft(preview.current, {body: resolutions.body === "current" ? selected.content : changes.body}, reason, changeKind);
    } else revisionFillDraft(preview.current, preview.changes, reason, changeKind);
    revisionStatus(uiLabel(preview.has_changes ? "research_revision_merge_applied" : "research_revision_merge_no_changes"), false);
  }

  revisionMergeApply.addEventListener("click", async function() {
    if (!revisionState.merge || revisionState.pending) return;
    revisionPending(true);
    try {
      await revisionPrepareMerge(revisionState.merge.draft, revisionState.merge.resolutions, true);
    } catch (error) {
      revisionStatus(uiFormat("research_revision_load_failed", {reason: String(error)}), true);
    } finally { revisionPending(false); }
  });
  revisionFieldsHost.addEventListener("input", function() {
    revisionState.merge = null;
    revisionMerge.hidden = true;
    revisionPending(false);
  });

  function revisionUpdateQueueControls() {
    if (revisionBatchReview) {
      revisionBatchReview.hidden = Boolean(revisionState.section || revisionState.staged) || !revisionBatch.entries.length;
      revisionBatchReview.textContent = uiCountFormat("research_revision_batch_review", revisionBatch.entries.length);
    }
    var queued = revisionBatch.entries.some(function(entry) {
      return entry.operation.kind === revisionState.kind && entry.operation.id === revisionState.id;
    });
    revisionBatchAdd.textContent = uiLabel(queued ? "research_revision_batch_replace" : "research_revision_batch_add");
    syncResearchDesktopDirty();
  }

  function revisionBatchStatus(message, error) {
    window.LixityComponents.setStatus(revisionBatchStatusHost, message, error ? "err" : "");
    revisionBatchStatusHost.hidden = !message;
  }

  function revisionBatchPending(pending) {
    revisionBatch.pending = pending;
    revisionBatchDialog.setAttribute("aria-busy", String(pending));
    revisionBatchDialog.querySelectorAll("button").forEach(function(button) { button.disabled = pending; });
    revisionBatchCheck.disabled = pending || !revisionBatch.entries.length;
    revisionBatchApply.disabled = pending || !revisionBatch.preview;
    syncResearchDesktopDirty();
  }

  function revisionBatchRender() {
    revisionBatchList.replaceChildren();
    revisionBatch.entries.forEach(function(entry, index) {
      var operation = entry.operation, record = entry.envelope.record;
      var item = document.createElement("li"), heading = document.createElement("h4"), meta = document.createElement("p");
      heading.textContent = record.title || uiLabel("research_revision_kind_" + operation.kind);
      meta.className = "ctl-note";
      meta.textContent = uiLabel("research_revision_kind_" + operation.kind) + " · " +
        uiFormat("research_revision_number", {revision: operation.expected_revision});
      var reason = document.createElement("p"), fields = document.createElement("dl");
      reason.textContent = uiLabel("research_revision_" + operation.change_kind) + ": " + operation.reason;
      Object.keys(operation.changes).forEach(function(name) {
        var term = document.createElement("dt"), value = document.createElement("dd");
        term.textContent = revisionMergeLabel(name, operation.kind);
        var before = document.createElement("p"), draft = document.createElement("pre");
        before.textContent = uiLabel("research_revision_merge_base") + ": " + (name === "dossier_revisions" ?
          revisionMergeValue(revisionFieldValue(record, name, false), name, operation.kind, entry.envelope) :
          revisionMergeValue(revisionFieldValue(record, name, true, entry.envelope)));
        draft.textContent = uiLabel("research_revision_merge_mine") + ": " + revisionMergeValue(operation.changes[name], name, operation.kind, entry.envelope);
        value.append(before, draft);
        fields.append(term, value);
      });
      var actions = document.createElement("div");
      actions.className = "row";
      ["edit", "remove"].forEach(function(action) {
        var button = document.createElement("button");
        button.type = "button";
        button.className = "ctl";
        button.dataset["batch" + (action === "edit" ? "Edit" : "Remove")] = String(index);
        button.textContent = uiLabel("research_revision_batch_" + action);
        actions.appendChild(button);
      });
      item.append(heading, meta, reason, fields, actions);
      revisionBatchList.appendChild(item);
    });
    revisionUpdateQueueControls();
    revisionBatchPending(revisionBatch.pending);
  }

  async function revisionBatchPrepare() {
    if (revisionBatch.pending || !revisionBatch.entries.length) return;
    var request = ++revisionBatch.request;
    revisionBatch.preview = null;
    revisionBatchPending(true);
    revisionBatchStatus(uiLabel("research_revision_batch_checking"), false);
    var preview = await researchApiPost("research-revision-batch-prepare", {
      operations: revisionBatch.entries.map(function(entry) { return entry.operation; })
    });
    if (request !== revisionBatch.request || !revisionBatchDialog.open) return;
    if (!preview.ok || !preview.ready || preview.project_id !== revisionBatch.projectId) {
      revisionBatchStatus(uiFormat("research_revision_batch_failed", {
        reason: preview.message || uiLabel(preview.project_id !== revisionBatch.projectId ? "research_revision_batch_project_changed" : "wizard_unknown_error")
      }), true);
    } else {
      revisionBatch.preview = preview;
      revisionBatchStatus(uiCountFormat("research_revision_batch_ready", preview.operations.length), false);
    }
    revisionBatchPending(false);
  }

  revisionBatchAdd.addEventListener("click", async function() {
    if (!revisionState.current || revisionState.pending || revisionEditBlocked() || revisionState.merge || revisionState.section) return;
    if (revisionBatch.entries.length && revisionState.current.project_id !== revisionBatch.projectId) {
      revisionStatus(uiLabel("research_revision_batch_project_changed"), true);
      return;
    }
    var operation = revisionDraft();
    if (!operation) return;
    var index = revisionBatch.entries.findIndex(function(entry) { return entry.operation.kind === operation.kind && entry.operation.id === operation.id; });
    if (index < 0 && revisionBatch.entries.length >= 100) {
      revisionStatus(uiLabel("research_revision_batch_limit"), true);
      return;
    }
    var session = revisionState.session;
    revisionPending(true);
    var preview = await researchApiPost("research-record-prepare", {kind: operation.kind, id: operation.id,
      base_revision: operation.expected_revision, changes: operation.changes});
    if (session !== revisionState.session || !researchRevisionDialog.open) return;
    if (!preview.ok || !preview.current || preview.current.project_id !== revisionState.current.project_id) {
      revisionStatus(uiFormat("research_revision_load_failed", {reason: preview.message || uiLabel("wizard_unknown_error")}), true);
    } else if (!preview.ready || preview.current.record.revision !== operation.expected_revision) {
      revisionState.merge = {baseRevision: operation.expected_revision, draft: operation.changes, resolutions: {}, preview: preview};
      revisionRenderMerge();
      revisionStatus(uiLabel("research_revision_batch_reconcile"), true);
      revisionMerge.scrollIntoView({block: "nearest"});
    } else if (!preview.has_changes) {
      revisionStatus(uiLabel("research_revision_merge_no_changes"), false);
    } else {
      operation.changes = preview.changes;
      revisionBatch.projectId = preview.current.project_id;
      var entry = {operation: operation, envelope: preview.current};
      if (index < 0) revisionBatch.entries.push(entry);
      else revisionBatch.entries[index] = entry;
      revisionBatch.preview = null;
      revisionBatch.request++;
      revisionFillDraft(preview.current, preview.changes, operation.reason, operation.change_kind);
      revisionUpdateQueueControls();
      revisionStatus(uiLabel(index < 0 ? "research_revision_batch_added" : "research_revision_batch_replaced"), false);
    }
    revisionPending(false);
  });

  if (revisionBatchReview) revisionBatchReview.addEventListener("click", function() {
    revisionBatchRender();
    revisionBatchDialog.showModal();
    revisionBatchPrepare();
  });
  revisionBatchCheck.addEventListener("click", revisionBatchPrepare);
  revisionBatchDialog.addEventListener("click", async function(event) {
    if (revisionBatch.pending) return;
    var edit = event.target.closest("[data-batch-edit]"), remove = event.target.closest("[data-batch-remove]");
    if (remove) {
      revisionBatch.entries.splice(Number(remove.dataset.batchRemove), 1);
      revisionBatch.preview = null;
      revisionBatch.request++;
      if (!revisionBatch.entries.length) revisionBatch.projectId = null;
      revisionBatchRender();
      revisionBatchStatus(revisionBatch.entries.length ? "" : uiLabel("research_revision_batch_empty"), false);
    } else if (edit) {
      var entry = revisionBatch.entries[Number(edit.dataset.batchEdit)];
      revisionBatchDialog.close();
      await revisionOpen(entry.operation.kind, entry.operation.id, "edit");
      if (!researchRevisionDialog.open || !revisionState.current) return;
      if (revisionState.current.project_id !== revisionBatch.projectId) {
        revisionStatus(uiLabel("research_revision_batch_project_changed"), true);
        return;
      }
      var latestRevision = revisionState.current.record.revision;
      revisionFillDraft(entry.envelope, entry.operation.changes, entry.operation.reason, entry.operation.change_kind);
      revisionStatus(uiLabel("research_revision_batch_restored"), false);
      if (latestRevision !== entry.operation.expected_revision) {
        revisionPending(true);
        try { await revisionPrepareMerge(entry.operation.changes, {}, false); }
        catch (error) { revisionStatus(uiFormat("research_revision_load_failed", {reason: String(error)}), true); }
        finally { revisionPending(false); }
      }
    }
  });
  document.getElementById("research-revision-batch-clear").addEventListener("click", function() {
    if (revisionBatch.pending) return;
    revisionBatch.entries = [];
    revisionBatch.projectId = null;
    revisionBatch.preview = null;
    revisionBatch.request++;
    revisionBatchRender();
    revisionBatchStatus(uiLabel("research_revision_batch_empty"), false);
  });
  revisionBatchDialog.addEventListener("close", function() { revisionBatch.request++; });
  revisionBatchDialog.addEventListener("cancel", function(event) { if (revisionBatch.pending) event.preventDefault(); });
  revisionBatchDialog.addEventListener("click", function(event) {
    if (revisionBatch.pending && (event.target === revisionBatchDialog || event.target.closest("[data-close-modal]"))) {
      event.preventDefault();
      event.stopPropagation();
    }
  }, true);

  function revisionRefreshLists() {
    refreshResearchDossiers(null, null, true);
    refreshResearchClaims();
    refreshResearchDecisions();
    if (document.querySelector('[data-rtab="review"].active')) refreshResearchEditorialReview();
  }

  revisionBatchApply.addEventListener("click", async function() {
    if (revisionBatch.pending || !revisionBatch.preview) return;
    var preview = revisionBatch.preview;
    revisionBatch.preview = null;
    revisionBatchPending(true);
    try {
      var response = await window.LixityComponents.request(API + "/research-revision-batch-apply", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify(researchBoundPayload({operations: preview.operations, expected_snapshot: preview.snapshot}))
      });
      var result = await response.json();
      if (!response.ok || !result.ok || result.project_id !== revisionBatch.projectId) {
        revisionBatchStatus(uiFormat(response.status === 400 || response.status === 409 ? "research_revision_batch_failed" : "research_revision_batch_uncertain", {
          reason: result.message || uiLabel("wizard_unknown_error")
        }), true);
      } else {
        revisionBatch.entries = [];
        revisionBatch.projectId = null;
        revisionBatchPending(false);
        revisionBatchDialog.close();
        revisionUpdateQueueControls();
        researchStatus(uiCountFormat("research_revision_batch_saved", result.records.length), true);
        revisionRefreshLists();
      }
    } catch (error) {
      revisionBatchStatus(uiFormat("research_revision_batch_uncertain", {reason: String(error)}), true);
    } finally { revisionBatchPending(false); }
  });

  function revisionSetStage(active) {
    revisionState.staged = active;
    revisionTabs.hidden = active;
    revisionStageHelp.hidden = !active;
    revisionStagePreview.hidden = !active;
    revisionStageProposal.replaceChildren();
    revisionFieldsHost.hidden = active;
    revisionLinkHelp.hidden = active;
    revisionReason.hidden = active;
    revisionReason.labels[0].hidden = active;
    revisionForm.querySelector(".research-revision-choice").hidden = active;
    revisionTitle.textContent = uiLabel(active ? "research_dossier_draft_revision_title" : "research_revision_title");
    revisionSave.textContent = uiLabel(active ? "research_dossier_draft_revision_save" : "research_revision_save");
    revisionDiscard.textContent = uiLabel(active ? "research_dossier_draft_revision_discard" :
      revisionState.kind === "dossier" ? "research_dossier_changes_discard" : "modal_cancel");
    revisionForm.setAttribute("aria-labelledby", active ? revisionTitle.id : revisionEditTab.id);
    if (active) {
      revisionForm.removeAttribute("role");
      researchRevisionDialog.setAttribute("aria-describedby", revisionStageHelp.id);
    } else {
      revisionForm.setAttribute("role", "tabpanel");
      researchRevisionDialog.removeAttribute("aria-describedby");
    }
  }

  function revisionRevealStageEditor(focus) {
    revisionStagePreview.hidden = true;
    revisionFieldsHost.hidden = false;
    if (focus) revisionFieldsHost.querySelector('textarea[name="body"]').focus();
  }

  revisionStageEdit.addEventListener("click", function() { revisionRevealStageEditor(true); });

  async function revisionOpen(kind, id, mode, section, baseRevision, historyRevision, staged) {
    if (window.LixitySite.readOnly && mode === "edit") return;
    if (!revisionSpecs[kind] || !id) return;
    revisionState.session++;
    var session = revisionState.session;
    revisionState.request++;
    revisionState.historyRequest++;
    revisionState.historyListRequest++;
    revisionState.kind = kind;
    revisionState.id = id;
    revisionState.context = researchReadContext();
    revisionSetStage(Boolean(staged));
    var pin = Number(historyRevision);
    revisionState.historyInitialRevision = mode === "history" && Number.isInteger(pin) && pin > 0 ? pin : null;
    revisionState.historySelectionRevision = null;
    revisionState.historyView = null;
    revisionState.historyEnvelope = null;
    revisionState.section = kind === "dossier" && mode === "edit" ? section || null : null;
    revisionState.sectionBase = revisionState.section ? Number(baseRevision) || null : null;
    revisionState.sectionContent = null;
    revisionState.current = null;
    revisionState.loading = false;
    revisionState.historyLoaded = false;
    revisionState.initial = {};
    revisionState.merge = null;
    revisionMerge.hidden = true;
    revisionPending(false);
    revisionFieldsHost.replaceChildren();
    revisionHistoryList.replaceChildren();
    revisionHistoryDetail.replaceChildren();
    revisionShowMeta(null);
    revisionVersions.open = false;
    revisionReload.hidden = true;
    revisionSave.disabled = true;
    revisionNotices(null);
    revisionShowCitations([]);
    revisionStatus(uiLabel("research_revision_loading"), false);
    revisionSetTab(mode);
    if (!researchRevisionDialog.open) researchRevisionDialog.showModal();
    await revisionLoadCurrent(true, staged && staged.data);
    if (session === revisionState.session && researchRevisionDialog.open) {
      revisionForm.scrollTop = 0;
      revisionHistoryPane.scrollTop = 0;
      if (staged && revisionState.current === staged.data) {
        var field = revisionFieldsHost.querySelector('textarea[name="body"]');
        field.value = staged.body;
        var position = staged.data.record.body.length;
        field.setSelectionRange(position, position);
        field.dispatchEvent(new Event("input", {bubbles: true}));
        revisionStageProposal.innerHTML = renderSafeMarkdown(staged.preview);
        revisionStagePreview.closest(".modal-scroll").scrollTop = 0;
        revisionStageEdit.focus({preventScroll: true});
        return true;
      }
      var focusTarget = mode === "edit" ? revisionFieldsHost.querySelector("input, textarea, select") : revisionHistoryTab;
      if (focusTarget) focusTarget.focus();
    }
  }

  researchRevisionDialog.addEventListener("close", function() {
    revisionState.session++;
    revisionState.request++;
    revisionState.historyRequest++;
    revisionState.historyListRequest++;
    revisionState.historyEnvelope = null;
    if (revisionState.kind === "dossier") revisionState.current = null;
    if (revisionState.staged) revisionSetStage(false);
    syncResearchDesktopDirty();
  });
  researchRevisionDialog.addEventListener("cancel", function(event) {
    if (revisionState.pending || revisionWithdrawalPending()) event.preventDefault();
  });
  researchRevisionDialog.addEventListener("click", function(event) {
    if ((revisionState.pending || revisionWithdrawalPending()) &&
        (event.target === researchRevisionDialog || event.target.closest("[data-close-modal]"))) {
      event.preventDefault();
      event.stopPropagation();
    }
  }, true);

  revisionVersions.addEventListener("toggle", function() {
    if (revisionVersions.open && revisionState.current && !revisionState.historyLoaded &&
        researchRevisionDialog.open && revisionContextMatches(revisionState.current)) revisionLoadHistory();
  });

  document.addEventListener("click", function(event) {
    if (researchRevisionDialog.open && revisionWithdrawalPending()) return;
    var edit = event.target.closest("[data-research-revise]");
    var history = event.target.closest("[data-research-history]");
    if (edit || history) {
      var button = edit || history;
      revisionOpen(edit ? edit.dataset.researchRevise : history.dataset.researchHistory,
        button.dataset.recordId, edit ? "edit" : "history", button.dataset.dossierSection, button.dataset.baseRevision,
        button.dataset.recordRevision);
      return;
    }
    if (!researchRevisionDialog.open) return;
    if (event.target.closest("#research-revision-edit-tab")) revisionSetTab("edit");
    else if (event.target.closest("#research-revision-history-tab")) revisionSetTab("history");
    else if (event.target.closest("[data-research-revision]")) {
      var revision = Number(event.target.closest("[data-research-revision]").dataset.researchRevision);
      if (Number.isInteger(revision) && revision > 0) {
        revisionState.historySelectionRevision = revision;
        revisionLoadHistorical(revision);
      }
    }
    else if (event.target.closest("#research-revision-reload")) {
      revisionState.sectionBase = null;
      revisionLoadCurrent(true);
    }
  });

  revisionForm.addEventListener("submit", async function(event) {
    event.preventDefault();
    if (!revisionState.current || revisionState.pending || revisionEditBlocked() || revisionState.merge) return;
    var operation = revisionDraft();
    if (!operation) return;
    var changes = operation.changes;
    revisionPending(true);
    var session = revisionState.session;
    var t0 = performance.now();
    var reviseUrl = API + "/research-record-revise";
    try {
      var expectedSnapshot = revisionState.current.snapshot;
      if (revisionState.section) {
        var sectionPreview = await researchApiPost("research-record-prepare", {
          kind: "dossier", id: revisionState.id, base_revision: revisionState.sectionBase,
          section: revisionState.section, changes: changes
        });
        if (session !== revisionState.session || !researchRevisionDialog.open) return;
        if (!sectionPreview.ok || !sectionPreview.current || sectionPreview.current.project_id !== revisionState.current.project_id) {
          revisionStatus(uiFormat("research_revision_save_failed", {reason: sectionPreview.message || uiLabel("wizard_unknown_error")}), true);
          return;
        }
        if (!sectionPreview.ready || sectionPreview.current.record.revision !== operation.expected_revision ||
            sectionPreview.current.snapshot !== revisionState.current.snapshot) {
          revisionState.merge = {baseRevision: revisionState.sectionBase, draft: changes, resolutions: {}, preview: sectionPreview};
          revisionRenderMerge();
          revisionStatus(uiLabel("research_revision_conflict"), true);
          return;
        }
        if (!sectionPreview.has_changes) { revisionStatus(uiLabel("research_revision_no_changes"), true); return; }
        operation.changes = sectionPreview.changes;
        operation.expected_revision = sectionPreview.current.record.revision;
        expectedSnapshot = sectionPreview.current.snapshot;
      }
      var response = await window.LixityComponents.request(reviseUrl, {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify(researchBoundPayload(Object.assign({}, operation, {expected_snapshot: expectedSnapshot})))
      });
      var data = await response.json();
      if (session !== revisionState.session) return;
      if (response.status === 409) {
        revisionStatus(uiLabel("research_revision_conflict"), true);
        revisionReload.hidden = revisionState.staged;
        await revisionPrepareMerge(changes, {}, false);
        if (session === revisionState.session && revisionState.staged && revisionState.merge) revisionRevealStageEditor(false);
      } else if (response.status === 413 && revisionState.staged) {
        revisionStatus(uiLabel("research_dossier_draft_too_large"), true);
      } else if (!response.ok || !data.ok) {
        revisionStatus(uiFormat("research_revision_save_failed", {reason: data.message || uiLabel("wizard_unknown_error")}), true);
      } else {
        revisionPending(false);
        revisionState.current = null;
        researchRevisionDialog.close();
        researchStatus(uiLabel("research_revision_saved"), true);
        revisionRefreshLists();
      }
    } catch (error) {
      LixityLog.error("research-record-revise error:", error);
      if (session === revisionState.session)
        revisionStatus(uiFormat("research_revision_save_failed", {reason: String(error)}), true);
    } finally {
      if (session === revisionState.session) revisionPending(false);
    }
  });
}

if (document.getElementById("research-manager")) { initResearchUI(); }

// Display intent has one owner; domain records and drafts keep their own owners.
(function() {
  "use strict";
  var active = document.querySelector(".view-pane.active");
  var value = {view: active ? active.dataset.viewPane : "analysis", analysisVisible: false,
    surface: "document", contextTool: "none", focus: false, transient: null};
  document.body.dataset.workspaceView = value.view;
  var listeners = [], suspendedTool = "none", suspendedAnalysis = false, focusSnapshot = null;
  function snapshot() { return Object.freeze(Object.assign({}, value)); }
  function dispatch(command) {
    var previous = snapshot();
    // A tool request leaves focus by restoring its arrangement before applying intent.
    if (value.focus && ["analysis", "surface", "tool", "view"].includes(command.type)) {
      Object.assign(value, focusSnapshot); value.focus = false; focusSnapshot = null;
    }
    if (command.type === "view") {
      if (!["analysis", "research", "project"].includes(command.value)) return;
      value.view = command.value; value.transient = null;
    } else if (command.type === "analysis") {
      value.analysisVisible = Boolean(command.value);
      if (!value.analysisVisible) {
        if (value.surface === "overview") {
          value.surface = "document";
          value.contextTool = suspendedTool;
        }
      }
    } else if (command.type === "surface") {
      if (command.value === "overview") {
        if (value.surface !== "overview") {
          suspendedTool = value.contextTool; suspendedAnalysis = value.analysisVisible;
        }
        value.analysisVisible = true; value.surface = "overview"; value.contextTool = "none";
      } else if (value.surface === "overview") {
        value.surface = "document";
        value.contextTool = command.contextTool !== undefined ? command.contextTool : suspendedTool;
        value.analysisVisible = command.analysisVisible === undefined ? suspendedAnalysis : Boolean(command.analysisVisible);
      } else {
        if (command.analysisVisible !== undefined) value.analysisVisible = Boolean(command.analysisVisible);
        if (command.contextTool !== undefined) value.contextTool = command.contextTool;
      }
      value.transient = null;
    } else if (command.type === "tool") {
      if (!["none", "analysis", "dossier", "research"].includes(command.value)) return;
      if (value.surface === "overview") value.analysisVisible = suspendedAnalysis;
      value.surface = "document"; value.contextTool = command.value;
      value.transient = null;
    } else if (command.type === "focus") {
      if (command.value && !value.focus) {
        focusSnapshot = snapshot(); value.focus = true; value.surface = "document"; value.contextTool = "none";
      } else if (!command.value && value.focus) {
        Object.assign(value, focusSnapshot); value.focus = false; focusSnapshot = null;
      }
    } else if (command.type === "transient") value.transient = command.value || null;
    else return;
    var next = snapshot();
    if (Object.keys(next).every(function(key) { return next[key] === previous[key]; })) return;
    document.body.dataset.workspaceView = next.view;
    document.body.classList.toggle("workbench-analysis", next.analysisVisible);
    document.body.classList.toggle("workbench-overview", next.surface === "overview");
    document.body.classList.toggle("reader-focus", next.focus && next.view === "analysis");
    listeners.slice().forEach(function(listener) { listener(next, previous); });
    document.dispatchEvent(new CustomEvent("lixity:workbench-change", {detail: next}));
  }
  window.LixityWorkbench = {state: snapshot, dispatch: dispatch, subscribe: function(listener) {
    listeners.push(listener); return function() { listeners = listeners.filter(function(item) { return item !== listener; }); };
  }};
})();

// Feedback follows committed state; it never owns navigation, focus or data.
(function() {
  "use strict";
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  var animations = new Map(), layers = new Map(), viewRevision = 0;
  var passage = null, passageTimer = null, passageRevision = 0;
  function cancel(node) {
    var animation = animations.get(node);
    if (animation) { animation.cancel(); animations.delete(node); }
  }
  function reveal(node) {
    if (!node) return;
    var previous = animations.get(node);
    var opacity = previous ? Number(getComputedStyle(node).opacity) : .72;
    cancel(node);
    if (reduced.matches || document.hidden || !node.animate || !node.getClientRects().length) return;
    // Opacity preserves the rectangles used by passage/selection restoration.
    var animation = node.animate([{opacity: opacity}, {opacity: 1}], {
      duration: 200, easing: "cubic-bezier(.2,.7,.3,1)", id: "lixity-reveal"
    });
    animations.set(node, animation);
    animation.onfinish = function() { if (animations.get(node) === animation) animations.delete(node); };
  }
  function visible(root, selector) {
    var nodes = [], chapters = new Map();
    Array.prototype.some.call(root.querySelectorAll(selector), function(node) {
      var chapter = node.closest(".chapter");
      if (chapter) {
        // One chapter bound avoids measuring every paragraph in offscreen chapters.
        if (!chapters.has(chapter)) chapters.set(chapter, chapter.getBoundingClientRect());
        var bounds = chapters.get(chapter);
        if (bounds.bottom <= 0 || bounds.top >= innerHeight) return false;
      }
      var rect = node.getBoundingClientRect();
      if (rect.height > 0 && rect.height <= innerHeight * 2 && rect.bottom > 0 && rect.top < innerHeight) nodes.push(node);
      return nodes.length === 8;
    });
    return nodes;
  }
  function markPassage(node) {
    ++passageRevision;
    clearTimeout(passageTimer);
    if (passage) passage.classList.remove("reader-return-target");
    passage = node;
    if (!node || !node.isConnected) return;
    // A static gutter remains useful when motion is disabled.
    node.classList.add("reader-return-target");
    passageTimer = setTimeout(function() { node.classList.remove("reader-return-target"); passage = null; }, 1400);
  }
  function view(pane) {
    var revision = ++viewRevision;
    var initialPassageRevision = passageRevision;
    animations.forEach(function(_, node) { cancel(node); });
    if (document.hidden) return;
    // Relation routes and Reader.restore finish their own scroll in this frame.
    requestAnimationFrame(function() { requestAnimationFrame(function() {
      if (document.hidden || revision !== viewRevision || !pane || !pane.getClientRects().length) return;
      if (!reduced.matches) visible(pane, ".chapter-head, .reader-structural, .ptext, .panel > h2, .research-navigation, .research-tab-pane > .ctl-note").forEach(reveal);
      // An explicit destination owns its settled cue, including while scrolling.
      if (passageRevision === initialPassageRevision && pane.id === "view-pane-analysis" && window.LixityReader) {
        var anchor = window.LixityReader.capture();
        if (anchor) markPassage(anchor.panel);
      }
    }); });
  }
  function analysis(chapters) {
    if (reduced.matches || document.hidden) return;
    visible(chapters, ".ptext, .strip, .chapter-head .meta").forEach(function(node) {
      if (!node.matches(".ptext")) { reveal(node); return; }
      clearTimeout(layers.get(node));
      node.classList.add("reader-layer-enter");
      layers.set(node, setTimeout(function() { node.classList.remove("reader-layer-enter"); layers.delete(node); }, 220));
    });
  }
  function surface(node) {
    if (!node) return;
    var previous = animations.get(node);
    var opacity = previous ? Number(getComputedStyle(node).opacity) : .78;
    cancel(node);
    if (reduced.matches || document.hidden || !node.animate || !node.getClientRects().length) return;
    // Opacity-only entrance preserves layout rectangles for synchronous measurements.
    var animation = node.animate([{opacity: opacity}, {opacity: 1}], {
      duration: 180, easing: "cubic-bezier(.16,1,.3,1)", id: "lixity-surface"
    });
    animations.set(node, animation);
    animation.onfinish = function() { if (animations.get(node) === animation) animations.delete(node); };
  }
  function status(node) {
    if (!node) return;
    cancel(node);
    if (reduced.matches || document.hidden || !node.animate || !node.getClientRects().length) return;
    var animation = node.animate([{opacity: .55}, {opacity: 1}], {
      duration: 160, easing: "cubic-bezier(.2,.7,.3,1)", id: "lixity-status"
    });
    animations.set(node, animation);
    animation.onfinish = function() { if (animations.get(node) === animation) animations.delete(node); };
  }
  reduced.addEventListener("change", function() {
    if (!reduced.matches) return;
    animations.forEach(function(_, node) { cancel(node); });
    layers.forEach(function(timer, node) { clearTimeout(timer); node.classList.remove("reader-layer-enter"); });
    layers.clear();
  });
  window.LixityMotion = {reveal: reveal, surface: surface, status: status, view: view, analysis: analysis, passage: markPassage};
})();

// Project surfaces: import, recent projects, view switching and the
// workspace bridges (extracted from dashboard.js).

// --- Workspace & Project Modals -------------------------------------------
var importedFileContent = "";
var importedFileRead = 0;
var researchTemplateChoice = null;
var manuscriptFile = null;
var manuscriptInput = document.getElementById("ms-file");
var manuscriptButton = document.querySelector('[data-action="load"]');

function supportedManuscriptFile(file) {
  return file && /\.(md|markdown|txt)$/i.test(file.name);
}

function manuscriptFileError(key) {
  var status = document.getElementById("ctl-status");
  if (status) {
    status.className = "ctl-status err";
    status.textContent = uiLabel(key || "manuscript_file_invalid");
  }
}

function selectManuscriptFiles(files) {
  if (!manuscriptInput) return;
  var valid = files && files.length === 1 && supportedManuscriptFile(files[0]);
  if (valid) manuscriptFile = files[0];
  var transfer = new DataTransfer();
  if (manuscriptFile) transfer.items.add(manuscriptFile);
  manuscriptInput.files = transfer.files;
  if (!valid) { manuscriptFileError(); return; }
  document.getElementById("manuscript-file-name").textContent = manuscriptFile.name;
  if (manuscriptButton && manuscriptButton.hasAttribute("aria-busy")) return;
  if (manuscriptButton) manuscriptButton.disabled = false;
  window.LixityComponents.setStatus("ctl-status", "");
}

function switchModalTab(targetPaneId) {
  var targetPane = document.getElementById(targetPaneId);
  var dialog = targetPane && targetPane.closest("dialog");
  if (!dialog) return;
  dialog.querySelectorAll(".modal-tab-btn[data-tab-target]").forEach(function (btn) {
    var isTarget = btn.dataset.tabTarget === targetPaneId;
    btn.classList.toggle("active", isTarget);
    btn.setAttribute("aria-selected", String(isTarget));
  });
  dialog.querySelectorAll(".modal-tab-pane").forEach(function (pane) {
    var active = pane.id === targetPaneId;
    pane.classList.toggle("active", active);
    pane.hidden = !active;
  });
}

function showProjectCreate(startWriting) {
  var modal = document.getElementById("modal-project-create");
  if (!modal || modal.open || typeof modal.showModal !== "function") return;
  // Discard responses from import attempts made before this opening.
  importedFileRead++;
  var feedback = document.getElementById("import-project-status");
  if (feedback) { feedback.textContent = ""; feedback.hidden = true; }
  switchModalTab(startWriting ? "tab-pane-scratch" : "tab-pane-import");
  modal.showModal();
  var first = document.getElementById(startWriting ? "new-proj-title" : "import-dropzone");
  if (first) first.focus();
  return modal;
}

function updateImportLanguagePreview() {
  var langEl = document.getElementById("import-fpc-lang");
  var langSelect = document.getElementById("import-proj-lang");
  if (langEl && langSelect && langSelect.selectedOptions.length) {
    langEl.textContent = langSelect.selectedOptions[0].textContent;
  }
}

function docxConversionNote(item) {
  var element = item && item.element;
  if (!["table", "drawing", "footnote"].includes(element)) return uiLabel("import_loss_other");
  var description = uiLabel("import_loss_" + element);
  if (!Number.isSafeInteger(item.position) || item.position < 1) return description;
  var position = uiFormat(element === "table" ? "import_loss_block" : "import_loss_paragraph", {
    number: item.position.toLocaleString(document.documentElement.lang || "en")
  });
  return position + " · " + description;
}

function resetImportPreview(submitBtn) {
  importedFileContent = "";
  if (submitBtn) submitBtn.disabled = true;
  var previewBox = document.getElementById("import-preview-box");
  if (previewBox) previewBox.style.display = "none";
  var lossEl = document.getElementById("import-fpc-loss");
  if (lossEl) { lossEl.replaceChildren(); lossEl.hidden = true; }
  return lossEl;
}

function processImportedFiles(files) {
  if (!files || !files.length) return;
  var submitBtn = document.getElementById("btn-submit-import-project");
  if (submitBtn && submitBtn.hasAttribute("aria-busy")) return;
  var file = files[0];
  var valid = files.length === 1 && (supportedManuscriptFile(file) || /\.docx$/i.test(file.name));
  // Keep the File snapshot, but allow choosing the same file again after a
  // failed read or a rejected drop (native pickers otherwise emit no change).
  var fileInput = document.getElementById("import-file-input");
  if (fileInput) fileInput.value = "";
  var read = ++importedFileRead;
  var lossEl = resetImportPreview(submitBtn);
  var feedback = document.getElementById("import-project-status");
  if (!valid) {
    if (feedback) {
      feedback.className = "ctl-status project-form-status err";
      feedback.textContent = uiLabel("import_file_invalid");
      feedback.hidden = false;
      feedback.scrollIntoView({block: "nearest"});
    }
    return;
  }
  var isDocx = /\.docx$/i.test(file.name);
  if (feedback) {
    feedback.className = "ctl-status project-form-status loading";
    feedback.textContent = uiLabel(isDocx ? "import_docx_converting" : "research_ingesting_reading");
    feedback.hidden = false;
  }

  if (isDocx) {
    var docxReader = new FileReader();
    docxReader.onload = async function (e) {
      if (read !== importedFileRead) return;
      var dataUrl = String(e.target.result || "");
      var base64Content = dataUrl.indexOf(",") !== -1 ? dataUrl.split(",")[1] : dataUrl;
      try {
        var apiUrl = window.LixitySite.endpoint("manuscript-import-preview");
        var res = await window.LixityComponents.request(apiUrl, {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({filename: file.name, content_base64: base64Content})
        });
        var data = await res.json();
        if (read !== importedFileRead) return;
        if (!res.ok || !data.ok) {
          throw new Error(data.message || uiLabel("manuscript_read_failed"));
        }
        importedFileContent = data.markdown || "";
        var cleanStem = file.name.replace(/\.[^/.]+$/, "").replace(/[-_]+/g, " ");
        var detectedTitle = cleanStem;
        var chapters = 0;
        if (Array.isArray(data.headings)) {
          var h1 = data.headings.find(function (h) { return h.level === 1; });
          if (h1 && h1.text) detectedTitle = h1.text.trim();
          chapters = data.headings.filter(function (h) { return h.level <= 2; }).length;
        }
        var words = Number(data.word_count) || (importedFileContent.trim().match(/\S+/g) || []).length;

        var previewBox = document.getElementById("import-preview-box");
        if (previewBox) previewBox.style.display = "flex";

        var fNameEl = document.getElementById("import-fpc-filename");
        if (fNameEl) fNameEl.textContent = file.name;

        var statsEl = document.getElementById("import-fpc-stats");
        if (statsEl) {
          statsEl.textContent = uiFormat("wizard_preview_stats", {
            words: words.toLocaleString(document.documentElement.lang || "en"),
            chapters: chapters
          });
        }
        updateImportLanguagePreview();

        var titleInput = document.getElementById("import-proj-title");
        if (titleInput) titleInput.value = detectedTitle;

        if (Array.isArray(data.loss_report) && data.loss_report.length > 0 && lossEl) {
          var titleSpan = document.createElement("div");
          titleSpan.className = "fpc-loss-title";
          titleSpan.textContent = uiCountFormat("import_loss_warning", data.loss_report.length);
          var list = document.createElement("ul");
          data.loss_report.forEach(function (item) {
            var li = document.createElement("li");
            li.textContent = docxConversionNote(item);
            list.appendChild(li);
          });
          lossEl.append(titleSpan, list);
          lossEl.hidden = false;
        }

        if (submitBtn && !submitBtn.hasAttribute("aria-busy")) {
          submitBtn.disabled = false;
        }
        if (feedback) { feedback.textContent = ""; feedback.hidden = true; }
      } catch (err) {
        if (read !== importedFileRead) return;
        if (feedback) {
          feedback.className = "ctl-status project-form-status err";
          feedback.textContent = err.message || uiLabel("manuscript_read_failed");
          feedback.hidden = false;
        }
      }
    };
    docxReader.onerror = function () {
      if (read !== importedFileRead) return;
      if (feedback) {
        feedback.className = "ctl-status project-form-status err";
        feedback.textContent = uiLabel("manuscript_read_failed");
        feedback.hidden = false;
      }
    };
    docxReader.readAsDataURL(file);
    return;
  }

  var reader = new FileReader();
  reader.onload = function (e) {
    if (read !== importedFileRead) return;
    var text = String(e.target.result || "");
    importedFileContent = text;

    // Detect title: first # Heading or file stem
    var titleMatch = text.match(/^#\s+([^\n\r]+)/m);
    var cleanStem = file.name.replace(/\.[^/.]+$/, "").replace(/[-_]+/g, " ");
    var detectedTitle = titleMatch ? titleMatch[1].trim() : cleanStem;

    // Detect chapters: count lines starting with ##
    var chapterMatches = text.match(/^##\s+[^\n\r]+/gm);
    var chapterCount = chapterMatches ? chapterMatches.length : 0;

    // Word count
    var words = (text.trim().match(/\S+/g) || []).length;

    // Update UI Preview
    var previewBox = document.getElementById("import-preview-box");
    if (previewBox) previewBox.style.display = "flex";

    var fNameEl = document.getElementById("import-fpc-filename");
    if (fNameEl) fNameEl.textContent = file.name;

    var statsEl = document.getElementById("import-fpc-stats");
    if (statsEl) {
      statsEl.textContent = uiFormat("wizard_preview_stats", {
        words: words.toLocaleString(document.documentElement.lang || "en"), chapters: chapterCount
      });
    }

    updateImportLanguagePreview();

    var titleInput = document.getElementById("import-proj-title");
    if (titleInput) {
      titleInput.value = detectedTitle;
    }

    if (submitBtn && !submitBtn.hasAttribute("aria-busy")) {
      submitBtn.disabled = false;
    }
    if (feedback) { feedback.textContent = ""; feedback.hidden = true; }
  };
  reader.onerror = function () {
    if (read !== importedFileRead) return;
    if (feedback) {
      feedback.className = "ctl-status project-form-status err";
      feedback.textContent = uiLabel("manuscript_read_failed");
      feedback.hidden = false;
    }
  };
  reader.readAsText(file);
}

var exampleOpening = false;
async function openExample(button, form, fragment) {
  if (exampleOpening) return;
  exampleOpening = true;
  try {
    await submitProjectForm(form, "project-create", {template: "warehouse-4"}, button, fragment);
  } finally {
    exampleOpening = false;
  }
}
document.querySelectorAll("[data-open-example]").forEach(function (exampleButton) {
  exampleButton.addEventListener("click", function () {
    void openExample(
      exampleButton,
      exampleButton.closest(".welcome-option") || exampleButton.closest(".empty-analysis-state") || exampleButton
    );
  });
});

// Use the checked paragraph identities so public excerpts need not embed sample prose.
const exampleTasks = {
  compare: [
    {paragraph: "3947427b301b000648966b8996e583af266f095034a61801f1055d941ba4d0a1",
      replacement: "Only then did she wonder why he had left the line blank."},
    {paragraph: "121d235657a4524c9c165f0c5eceb395fec90b33646b1c22dd312d47450319cd",
      replacement: "Schritte hinter dem Tor. Mara hob die Hand. Der Wächter erstarrte. Noch ein Schritt. Dann kam Ivo um die Ecke, den Mantel über dem Arm."},
  ],
  source: [
    {paragraph: "87fdbdbf2f70fd128d261618d69bf4d3d51733e9e88a3e385966b14f6a7bdf1b"},
    {paragraph: "b01a6e4cfecbeae4b46eaef5cc00de569e9595fdacfbbdc6bd80083de5e641bf"},
  ],
};
document.querySelectorAll("[data-example-task]").forEach(function(button) {
  button.addEventListener("click", function() {
    void openExample(button, button.closest("[data-welcome-tasks]"), "#example-task-" + button.dataset.exampleTask);
  });
});

window.addEventListener("load", function() {
  const match = /^#example-task-(compare|source)$/.exec(location.hash);
  if (!match || document.body.dataset.readOnly === "true") return;
  history.replaceState(history.state, "", location.pathname + location.search);
  const tasks = exampleTasks[match[1]];
  const links = window.LixityManuscriptLinks;
  const panels = Array.from(document.querySelectorAll("#chapters .ptext")).filter(function(panel) {
    return tasks.some(task => task.paragraph === panel.dataset.paragraphSha256);
  });
  if (panels.length !== 1) return;
  const panel = panels[0];
  const task = tasks.find(item => item.paragraph === panel.dataset.paragraphSha256);
  links.navigate(panel);
  if (task.replacement) {
    void window.LixityManuscriptEditor?.openParagraphComparison(panel, links.text(panel), task.replacement);
  } else {
    void links.passage?.(panel);
  }
});

document.addEventListener("click", function (event) {
  var manuscriptDrop = event.target.closest("#manuscript-dropzone");
  if (manuscriptDrop && event.target !== manuscriptInput) {
    if (manuscriptInput) manuscriptInput.click();
    return;
  }
  var tabBtn = event.target.closest(".modal-tab-btn");
  if (tabBtn && tabBtn.dataset.tabTarget) {
    switchModalTab(tabBtn.dataset.tabTarget);
    return;
  }

  var newBtn = event.target.closest("#btn-modal-new-project, #hero-btn-new-project, #hero-btn-write, #analysis-empty-import");
  if (newBtn) {
    showProjectCreate(newBtn.id === "hero-btn-write");
    return;
  }

  var recentBtn = event.target.closest("[data-recent-project-path]");
  if (recentBtn) {
    openExistingProject(recentBtn.dataset.recentProjectPath, false);
    return;
  }
  var clearRecent = event.target.closest("[data-clear-recent-projects]");
  if (clearRecent) {
    void clearRecentProjects();
    return;
  }
  var openBtn = event.target.closest("#btn-modal-open-project, #hero-btn-open-project");
  if (openBtn) {
    openExistingProject(null, openBtn.id === "hero-btn-open-project");
    return;
  }

  var importDrop = event.target.closest("#import-dropzone");
  if (importDrop) {
    var fileInput = document.getElementById("import-file-input");
    if (fileInput && event.target !== fileInput) fileInput.click();
    return;
  }

  var switchToImportBtn = event.target.closest("#link-switch-to-import");
  if (switchToImportBtn) {
    var modalOpen = document.getElementById("modal-project-open");
    if (modalOpen && typeof modalOpen.close === "function") modalOpen.close();
    showProjectCreate(false);
    return;
  }

  var closeBtn = event.target.closest("[data-close-modal]");
  if (closeBtn) {
    var dialog = closeBtn.closest("dialog");
    if (dialog && typeof dialog.close === "function") dialog.close();
    return;
  }

  if (event.target.tagName === "DIALOG" && event.target.classList.contains("lixity-modal")) {
    var rect = event.target.getBoundingClientRect();
    var isInDialog = (rect.top <= event.clientY && event.clientY <= rect.top + rect.height
      && rect.left <= event.clientX && event.clientX <= rect.left + rect.width);
    if (!isInDialog) {
      if (typeof event.target.requestClose === "function") {
        event.target.requestClose();
      } else {
        var cancelEvent = new Event("cancel", { cancelable: true });
        if (event.target.dispatchEvent(cancelEvent) && typeof event.target.close === "function") {
          event.target.close();
        }
      }
    }
  }
});

// Dropzone Drag & Drop events
["dragenter", "dragover"].forEach(function (eventName) {
  document.addEventListener(eventName, function (e) {
    var dropzone = e.target.closest(".file-dropzone");
    if (dropzone) {
      e.preventDefault();
      dropzone.classList.add("dragover");
    }
  });
});

["dragleave", "drop"].forEach(function (eventName) {
  document.addEventListener(eventName, function (e) {
    var dropzone = e.target.closest(".file-dropzone");
    if (dropzone) {
      dropzone.classList.remove("dragover");
    }
  });
});

document.addEventListener("drop", function (e) {
  if (e.target.closest("#manuscript-dropzone")) {
    e.preventDefault();
    selectManuscriptFiles(e.dataTransfer && e.dataTransfer.files);
    return;
  }
  var importDrop = e.target.closest("#import-dropzone");
  if (importDrop && e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) {
    e.preventDefault();
    processImportedFiles(e.dataTransfer.files);
    return;
  }
});

document.addEventListener("change", function (event) {
  if (event.target === manuscriptInput) {
    selectManuscriptFiles(event.target.files);
    return;
  }
  if (event.target.id === "import-proj-lang") {
    updateImportLanguagePreview();
  }
  if (event.target.id === "import-file-input" && event.target.files && event.target.files.length) {
    processImportedFiles(event.target.files);
    return;
  }

  if (event.target.name === "proj_template") {
    document.querySelectorAll(".template-card").forEach(function (card) {
      card.classList.toggle("active", card.contains(event.target));
    });
    var rBox = document.getElementById("new-proj-research");
    if (rBox) {
      if (event.target.value === "research") {
        if (researchTemplateChoice === null) researchTemplateChoice = rBox.checked;
        rBox.checked = true;
        rBox.disabled = true;
      } else {
        rBox.disabled = false;
        if (researchTemplateChoice !== null) rBox.checked = researchTemplateChoice;
        researchTemplateChoice = null;
      }
      document.getElementById("new-proj-research-required").hidden = !rBox.disabled;
    }
  }
});

var RECENT_PROJECTS_KEY = "lixity:recent-projects";
var RECENT_PROJECTS_LIMIT = 8;
var desktopHistory = typeof window.lixityDesktop?.recentProjects === "function" ? window.lixityDesktop : null;
var desktopRecentProjects = [];
var desktopRecentRevision = 0;
var desktopLegacyChecked = false;
var desktopCleanupPending = false;

function browserRecentPaths() {
  try {
    var raw = localStorage.getItem(RECENT_PROJECTS_KEY);
    if (raw === null) return [];
    var parsed = JSON.parse(raw);
    if (Array.isArray(parsed)) {
      var paths = [];
      for (var item of parsed) {
        if (typeof item !== "string" || !item.trim() || item.length > 8192) continue;
        var path = item.trim();
        if (!paths.includes(path)) paths.push(path);
        if (paths.length === RECENT_PROJECTS_LIMIT) break;
      }
      return paths;
    }
  } catch (_) {
    return null;
  }
  return null;
}

function showRecentProjectsFailure(key) {
  document.querySelectorAll("[data-recent-projects]").forEach(function(wrap) {
    var status = wrap.querySelector("[data-recent-project-status]");
    if (status) {
      status.textContent = uiLabel(key);
      status.hidden = false;
      wrap.hidden = false;
    }
  });
}

async function refreshRecentProjects() {
  if (!desktopHistory) {
    renderRecentProjects();
    return;
  }
  var revision = ++desktopRecentRevision;
  var legacyPaths = desktopLegacyChecked ? [] : browserRecentPaths();
  try {
    var entries = await desktopHistory.recentProjects(legacyPaths?.length ? legacyPaths : null);
    if (!Array.isArray(entries)) throw new Error("Invalid desktop project history");
    if (legacyPaths) desktopLegacyChecked = true;
    if (legacyPaths?.length || desktopCleanupPending) {
      try {
        localStorage.removeItem(RECENT_PROJECTS_KEY);
        desktopCleanupPending = false;
      } catch (_) {
        // Retry cleanup on refresh without sending the paths to native storage again.
        desktopCleanupPending = true;
      }
    }
    if (revision === desktopRecentRevision) {
      desktopRecentProjects = entries;
      renderRecentProjects();
      if (desktopCleanupPending) showRecentProjectsFailure("recent_projects_clear_failed");
    }
  } catch (_) {
    if (revision === desktopRecentRevision) showRecentProjectsFailure("recent_projects_update_failed");
  }
}

async function changeDesktopRecentProjects(change, failureKey) {
  var revision = ++desktopRecentRevision;
  try {
    var entries = await change();
    if (revision !== desktopRecentRevision) {
      // A refresh or another action may have read the old store while this write ran.
      await refreshRecentProjects();
      return;
    }
    if (!Array.isArray(entries)) throw new Error("Invalid desktop project history");
    desktopRecentProjects = entries;
    renderRecentProjects();
  } catch (_) {
    if (revision === desktopRecentRevision) showRecentProjectsFailure(failureKey);
  }
}

async function recordRecentWorkspace(browserPath, desktopPath, title, language) {
  if (desktopHistory) {
    if (typeof desktopPath === "string" && desktopPath) {
      await changeDesktopRecentProjects(function() {
        return desktopHistory.recordRecentProject(desktopPath, title, language);
      }, "recent_projects_update_failed");
    }
    return;
  }
  if (typeof browserPath !== "string" || !browserPath.trim()) return;
  var path = browserPath.trim();
  updateBrowserHistory(path, true);
}

function updateBrowserHistory(path, add) {
  // Never replace an unreadable history with an empty list.
  var current = browserRecentPaths();
  if (current === null) {
    if (!add || document.querySelector("[data-recent-projects]:not([hidden])")) {
      showRecentProjectsFailure("recent_projects_update_failed");
    }
    return;
  }
  var paths = current.filter(function(item) { return item !== path; });
  if (add) paths.unshift(path);
  try {
    localStorage.setItem(RECENT_PROJECTS_KEY, JSON.stringify(paths.slice(0, RECENT_PROJECTS_LIMIT)));
  } catch (_) {
    showRecentProjectsFailure("recent_projects_update_failed");
    return;
  }
  renderRecentProjects();
}

async function removeRecentProject(path) {
  if (desktopHistory) {
    await changeDesktopRecentProjects(function() {
      return desktopHistory.removeRecentProject(path);
    }, "recent_projects_update_failed");
    return;
  }
  updateBrowserHistory(path, false);
}

async function clearRecentProjects() {
  if (desktopHistory) {
    await changeDesktopRecentProjects(function() {
      return desktopHistory.clearRecentProjects();
    }, "recent_projects_clear_failed");
    return;
  }
  try {
    localStorage.removeItem(RECENT_PROJECTS_KEY);
    renderRecentProjects();
  } catch (_) {
    showRecentProjectsFailure("recent_projects_clear_failed");
  }
}

function renderRecentProjects() {
  var recents = desktopHistory
    ? desktopRecentProjects.slice(0, RECENT_PROJECTS_LIMIT)
    : browserRecentPaths()?.map(function(path) { return {path: path}; });
  if (!recents) return;
  document.querySelectorAll("[data-recent-projects]").forEach(function(wrap) {
    var list = wrap.querySelector("[data-recent-project-list]");
    var status = wrap.querySelector("[data-recent-project-status]");
    var losesFocus = !recents.length && wrap.contains(document.activeElement);
    wrap.hidden = !recents.length;
    if (losesFocus) {
      var openControl = document.getElementById(wrap.id === "open-project-recent" ? "open-proj-choose" : "hero-btn-open-project");
      if (openControl) openControl.focus({preventScroll: true});
    }
    if (!list) return;
    list.replaceChildren();
    if (status) status.hidden = true;
    recents.forEach(function(recent) {
      var path = recent.path;
      var item = document.createElement("li");
      item.className = "recent-project-item";

      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "recent-project-btn";
      btn.dataset.recentProjectPath = path;
      btn.title = path;
      btn.disabled = recent.exists === false;

      var isFile = /\.(md|markdown|txt|docx|pdf|html|epub)$/i.test(path);
      var icon = document.createElement("span");
      icon.className = "recent-project-icon";
      icon.setAttribute("aria-hidden", "true");
      icon.textContent = isFile ? "📄" : "📁";

      var textWrap = document.createElement("div");
      textWrap.className = "recent-project-text";

      var parts = path.replace(/[\\/]+$/, "").split(/[\\/]/);
      var name = recent.title || parts[parts.length - 1] || path;
      var dir = parts.length > 1 ? parts.slice(0, -1).join("/") : "";

      var nameEl = document.createElement("span");
      nameEl.className = "recent-project-name";
      nameEl.textContent = name;

      var dirEl = document.createElement("span");
      dirEl.className = "recent-project-dir";
      dirEl.textContent = btn.disabled ? uiLabel("project_structure_state_missing") : dir;

      textWrap.append(nameEl, dirEl);
      btn.append(icon, textWrap);

      var del = document.createElement("button");
      del.type = "button";
      del.className = "ctl ctl-compact ctl-icon ctl-remove recent-project-del";
      del.innerHTML = '<span aria-hidden="true">✕</span>';
      del.setAttribute("aria-label", uiLabel("remove_recent_project") + " " + path);
      del.title = uiLabel("remove_recent_project");
      del.addEventListener("click", function(e) {
        e.stopPropagation();
        void removeRecentProject(path);
      });

      item.append(btn, del);
      list.appendChild(item);
    });
  });
}

function openExistingProject(path, browse) {
  void refreshRecentProjects();
  var modal = document.getElementById("modal-project-open");
  var input = document.getElementById("open-proj-path");
  if (!modal || typeof modal.showModal !== "function") return;
  if (typeof path === "string" && input) input.value = path;
  if (!modal.open) modal.showModal();
  if (browse) document.getElementById("open-proj-choose").click();
  else if (typeof path === "string" && input) input.focus();
  else document.getElementById("open-proj-choose").focus();
}

void refreshRecentProjects();
if (desktopHistory) window.addEventListener("focus", refreshRecentProjects);

function projectPathMessage(data) {
  switch (data && data.code) {
    case "restore-backup": return uiLabel("backup_restore_hint");
    case "path-missing": return uiLabel("wizard_path_missing");
    case "path-unreadable": return uiLabel("wizard_path_unreadable");
    case "invalid-project-path": return uiLabel("wizard_path_invalid");
    case "unsupported-manuscript-type": return uiLabel("wizard_path_unsupported_type");
    case "ambiguous-manuscript": return uiLabel("wizard_path_ambiguous_manuscript");
    case "configured-manuscript-missing": return uiLabel("wizard_path_configured_manuscript_missing");
    case "manuscript-missing": return uiLabel("wizard_path_manuscript_missing");
    case "example-folder-exists": return uiLabel("welcome_sample_exists");
    case "example-unavailable": return uiLabel("welcome_sample_error");
    case "project-folder-exists": return uiLabel("wizard_project_folder_exists");
    case "project-folder-unavailable": return uiLabel("wizard_project_folder_unavailable");
    default: return "";
  }
}

async function submitProjectForm(form, action, payload, button, workspaceFragment) {
  if (button && button.disabled) return;
  var feedback = form.querySelector(".project-form-status");
  if (feedback) {
    feedback.hidden = true;
    feedback.textContent = "";
  }
  var result = await runAction(action, payload, button, undefined, undefined, workspaceFragment);
  if (result && result.code === "unknown-manuscript-edition") rememberManuscriptEdition(payload.path, null);
  if (result && result.ok) {
    var projectFolder = result.workspace_root || result.path;
    if (payload.edition && projectFolder) rememberManuscriptEdition(projectFolder, payload.edition);
    var openedPath = payload.edition ? projectFolder : result.manuscript || projectFolder || payload.path;
    await recordRecentWorkspace(
      openedPath, projectFolder || openedPath,
      result.title || payload.title || null, result.language || payload.language || null
    );
    var modal = form.closest("dialog");
    if (modal && typeof modal.close === "function") modal.close();
  } else if (feedback) {
    feedback.className = "ctl-status project-form-status err";
    feedback.textContent = projectPathMessage(result) || uiFormat("wizard_action_failed", {
      reason: (result && result.message) || uiLabel("wizard_unknown_error")
    });
    feedback.hidden = false;
    feedback.scrollIntoView({block: "nearest"});
  }
}

// Form: Import existing manuscript
var formImport = document.getElementById("form-project-import");
if (formImport) {
  formImport.addEventListener("submit", async function (e) {
    e.preventDefault();
    var titleEl = document.getElementById("import-proj-title");
    var title = titleEl ? titleEl.value.trim() : "";
    if (!title) return;

    var langEl = document.getElementById("import-proj-lang");
    var lang = langEl ? langEl.value : "";
    if (!lang) return;
    var pathEl = document.getElementById("import-proj-path");
    var folder = pathEl ? pathEl.value.trim() : "";
    var researchEl = document.getElementById("import-proj-research");
    var initResearch = Boolean(researchEl && researchEl.checked);
    var authorEl = document.getElementById("import-proj-author");
    var author = authorEl ? authorEl.value.trim() : "";

    var submitBtn = document.getElementById("btn-submit-import-project");
    await submitProjectForm(formImport, "project-create", {
      title: title,
      language: lang,
      author_name: author,
      path: folder,
      content: importedFileContent,
      init_research: initResearch
    }, submitBtn);
  });
}

// Form: Start new project from scratch
var formCreate = document.getElementById("form-project-create");
if (formCreate) {
  formCreate.addEventListener("submit", async function (e) {
    e.preventDefault();
    var titleEl = document.getElementById("new-proj-title");
    var title = titleEl ? titleEl.value.trim() : "";
    if (!title) return;
    var langEl = document.getElementById("new-proj-lang");
    var lang = langEl ? langEl.value : "";
    if (!lang) return;
    var pathEl = document.getElementById("new-proj-path");
    var folder = pathEl ? pathEl.value.trim() : "";
    var templateEl = document.querySelector('input[name="proj_template"]:checked');
    var template = templateEl ? templateEl.value : "minimal";
    var researchEl = document.getElementById("new-proj-research");
    var initResearch = Boolean(researchEl && researchEl.checked);
    var authorEl = document.getElementById("new-proj-author");
    var author = authorEl ? authorEl.value.trim() : "";

    var submitBtn = document.getElementById("btn-submit-create-project");
    await submitProjectForm(formCreate, "project-create", {
      title: title,
      language: lang,
      author_name: author,
      path: folder,
      template: template,
      init_research: initResearch
    }, submitBtn);
  });
}

// Browse local paths without changing the project until the form is submitted.
var openChooser = document.getElementById("open-project-chooser");
if (openChooser) {
  var chooseButton = document.getElementById("open-proj-choose");
  var chooseClose = document.getElementById("open-project-chooser-close");
  var chooseHome = document.getElementById("open-project-chooser-home");
  var chooseParent = document.getElementById("open-project-chooser-parent");
  var chooseFolder = document.getElementById("open-project-chooser-select-folder");
  var choosePath = document.getElementById("open-project-chooser-path");
  var chooseList = document.getElementById("open-project-chooser-list");
  var chooseStatus = document.getElementById("open-project-chooser-status");
  var chooseProject = document.getElementById("open-project-chooser-project");
  var openPathInput = document.getElementById("open-proj-path");
  var currentChoosePath = "";
  var parentChoosePath = null;
  var chooseRequest = 0;

  function closeOpenChooser(focusTarget) {
    chooseRequest++;
    openChooser.hidden = true;
    chooseButton.setAttribute("aria-expanded", "false");
    if (focusTarget) focusTarget.focus();
  }

  function chooseMessage(message, error) {
    chooseStatus.textContent = message;
    chooseStatus.setAttribute("role", error ? "alert" : "status");
    chooseStatus.classList.toggle("err", Boolean(error));
  }

  function selectOpenPath(path) {
    openPathInput.value = path;
    var formStatus = document.getElementById("open-project-status");
    if (formStatus) {
      formStatus.textContent = "";
      formStatus.hidden = true;
    }
    closeOpenChooser(openPathInput);
  }

  async function loadOpenChooser(path, focusEntry) {
    var request = ++chooseRequest;
    chooseParent.disabled = true;
    chooseList.setAttribute("aria-busy", "true");
    chooseFolder.disabled = true;
    chooseMessage(uiLabel("wizard_choose_loading"), false);
    var url = window.LixitySite.endpoint("project-paths", path ? "path=" + encodeURIComponent(path) : "");
    try {
      var response = await window.LixityComponents.request(url);
      var data = await response.json();
      if (request !== chooseRequest || openChooser.hidden) return;
      if (!response.ok || !data.ok || typeof data.path !== "string" || !Array.isArray(data.entries)) {
        chooseMessage(projectPathMessage(data) || uiLabel("wizard_choose_unavailable"), true);
        return;
      }
      currentChoosePath = data.path;
      parentChoosePath = typeof data.parent === "string" ? data.parent : null;
      choosePath.textContent = currentChoosePath;
      chooseList.replaceChildren();
      if (chooseProject) {
        var probe = data.project && typeof data.project === "object" ? data.project : null;
        if (probe && probe.detected === true) {
          var details = [];
          details.push(typeof probe.title === "string" && probe.title ? probe.title : uiLabel("chooser_project_badge"));
          if (typeof probe.language === "string" && probe.language) details.push(probe.language.toUpperCase());
          if (typeof probe.manuscript === "string" && probe.manuscript) details.push(probe.manuscript);
          chooseProject.textContent = uiFormat("chooser_project_found", {details: details.join(" · ")});
          chooseProject.classList.add("detected");
        } else {
          chooseProject.textContent = chooseProject.dataset.empty || "";
          chooseProject.classList.remove("detected");
        }
      }
      chooseParent.disabled = !parentChoosePath;
      chooseFolder.disabled = false;
      data.entries.forEach(function(entry) {
        if (!entry || typeof entry.name !== "string" || typeof entry.path !== "string" ||
            !["directory", "manuscript"].includes(entry.kind)) return;
        var item = document.createElement("li");
        var button = document.createElement("button");
        button.type = "button";
        button.className = "ctl project-chooser-entry";
        button.dataset.openPathKind = entry.kind;
        button.dataset.openPath = entry.path;
        button.setAttribute("aria-label", uiFormat(
          entry.kind === "directory" ? "wizard_choose_directory_entry" : "wizard_choose_manuscript_entry",
          { name: entry.name }
        ));
        var icon = document.createElement("span");
        icon.setAttribute("aria-hidden", "true");
        icon.textContent = entry.kind === "directory" ? "📁" : "📄";
        var name = document.createElement("span");
        name.textContent = entry.name;
        button.append(icon, name);
        if (entry.kind === "directory" && entry.project === true) {
          // The badge sits beside the entry button: inside it, it would change
          // the button's text and break exact-text filters (tests, tooling).
          var badge = document.createElement("span");
          badge.className = "project-chooser-badge";
          badge.textContent = uiLabel("chooser_project_badge");
          item.appendChild(badge);
        }
        item.appendChild(button);
        chooseList.appendChild(item);
      });
      chooseMessage(chooseList.children.length === 0 ? uiLabel("wizard_choose_empty") :
        (data.truncated ? uiLabel("wizard_choose_truncated") : ""), false);
      if (focusEntry) (chooseList.querySelector("button") || chooseFolder).focus();
    } catch (error) {
      LixityLog.error("loadOpenChooser error:", error);
      if (request === chooseRequest && !openChooser.hidden) {
        chooseMessage(uiLabel("wizard_choose_unavailable"), true);
      }
    } finally {
      if (request === chooseRequest) {
        chooseList.removeAttribute("aria-busy");
        chooseParent.disabled = !parentChoosePath;
        chooseFolder.disabled = !currentChoosePath;
      }
    }
  }

  chooseButton.addEventListener("click", async function() {
    if (window.lixityDesktop && typeof window.lixityDesktop.pickProjectDirectory === "function") {
      try {
        var picked = await window.lixityDesktop.pickProjectDirectory();
        if (picked && typeof picked.path === "string" && picked.path.trim()) {
          selectOpenPath(picked.path.trim());
        }
        return;
      } catch (error) {
        LixityLog.error("desktop pickProjectDirectory error:", error);
      }
    }
    if (!openChooser.hidden) {
      closeOpenChooser(chooseButton);
      return;
    }
    var path = openPathInput.value.trim() || currentChoosePath || null;
    currentChoosePath = "";
    parentChoosePath = null;
    choosePath.textContent = "";
    chooseList.replaceChildren();
    if (chooseProject) {
      chooseProject.textContent = "";
      chooseProject.classList.remove("detected");
    }
    openChooser.hidden = false;
    chooseButton.setAttribute("aria-expanded", "true");
    loadOpenChooser(path, false);
  });
  chooseClose.addEventListener("click", function() { closeOpenChooser(chooseButton); });
  chooseHome.addEventListener("click", function() { loadOpenChooser(null, true); });
  chooseParent.addEventListener("click", function() {
    if (parentChoosePath) loadOpenChooser(parentChoosePath, true);
  });
  chooseFolder.addEventListener("click", function() {
    if (currentChoosePath) selectOpenPath(currentChoosePath);
  });
  chooseList.addEventListener("click", function(event) {
    var button = event.target.closest("[data-open-path-kind]");
    if (!button || !chooseList.contains(button)) return;
    if (button.dataset.openPathKind === "directory") loadOpenChooser(button.dataset.openPath, true);
    else selectOpenPath(button.dataset.openPath);
  });
  document.getElementById("modal-project-open").addEventListener("close", function() {
    closeOpenChooser(null);
  });
}

// A failed removal must still invalidate a stale edition for the next open.
var pendingProjectPreferences = new Map();

function saveProjectPreference(key, value) {
  try {
    if (value) localStorage.setItem(key, value);
    else localStorage.removeItem(key);
    pendingProjectPreferences.delete(key);
  } catch (_) {
    pendingProjectPreferences.set(key, value);
  }
}

function projectPreference(key) {
  if (pendingProjectPreferences.has(key)) return pendingProjectPreferences.get(key);
  try {
    return localStorage.getItem(key);
  } catch (_) {
    return null;
  }
}

function readProjectJson(key) {
  try { return JSON.parse(projectPreference(key)); }
  catch (_) { return null; }
}

function rememberManuscriptEdition(root, id) {
  saveProjectPreference("lixity.manuscript-edition:" + root, id);
}

function projectOpenPayload(path) {
  var id = projectPreference("lixity.manuscript-edition:" + path);
  return id ? {path: path, edition: id} : {path: path};
}

// Form: Open existing path
var formOpen = document.getElementById("form-project-open");
document.querySelectorAll(".project-form-status").forEach(function(status) {
  var form = status.closest("form");
  if (form) form.addEventListener("input", function() {
    status.textContent = "";
    status.hidden = true;
  });
});
if (formOpen) {
  formOpen.addEventListener("submit", async function (e) {
    e.preventDefault();
    var pathEl = document.getElementById("open-proj-path");
    var path = pathEl ? pathEl.value.trim() : "";
    if (!path) return;

    var submitBtn = document.getElementById("btn-submit-open-project");
    var selection = projectOpenPayload(path);
    if (pathEl.dataset.restoredRoot === path && pathEl.dataset.restoredEdition) {
      selection.edition = pathEl.dataset.restoredEdition;
    }
    await submitProjectForm(formOpen, "project-open", selection, submitBtn);
  });
}

// Workspace Navigation (3 Main Views)
var workspaceScrollPositions = Object.create(null);
var workspaceNavigationRevision = 0;
document.addEventListener("lixity:workbench-change", function() { ++workspaceNavigationRevision; });
function switchActiveView(viewName, restorePosition, preserveHash) {
  if (!viewName) return;
  if (window.LixitySite.readOnly && (viewName === "project" || (viewName === "research" && !researchContextToken()))) return;
  var tabs = document.querySelectorAll(".view-nav-tab");
  var panes = document.querySelectorAll(".view-pane");
  if (!panes.length || !Array.from(panes).some(function(pane) { return pane.dataset.viewPane === viewName; })) return;
  var previous = document.querySelector(".view-pane.active");
  if (!preserveHash && (restorePosition || (previous && previous.dataset.viewPane !== viewName))) {
    // Explicit workspace intent supersedes fragment events already queued by
    // an earlier passage jump, without adding a browser-history entry.
    try { history.replaceState(null, "", location.pathname + location.search + "#view-" + viewName); }
    catch (_) { /* The workspace remains usable without URL persistence. */ }
  }
  if (window.LixityWorkbench) window.LixityWorkbench.dispatch({type: "view", value: viewName});
  if (previous && previous.dataset.viewPane !== viewName) {
    workspaceScrollPositions[previous.dataset.viewPane] = window.scrollY;
  }
  tabs.forEach(function(tab) {
    var isActive = tab.dataset.view === viewName;
    tab.classList.toggle("active", isActive);
    tab.setAttribute("aria-selected", isActive ? "true" : "false");
  });
  panes.forEach(function(pane) {
    var isPaneActive = pane.dataset.viewPane === viewName;
    pane.classList.toggle("active", isPaneActive);
  });
  saveProjectPreference("lixity_active_view", viewName);
  if (viewName === "analysis") {
    window.dispatchEvent(new Event("resize"));
  }
  document.dispatchEvent(new Event("lixity:viewchange"));
  // Explicit workspace navigation resumes its own reading position. Hash and
  // evidence jumps keep control of their more specific destination.
  if (restorePosition && previous && previous.dataset.viewPane !== viewName) {
    window.scrollTo({top: workspaceScrollPositions[viewName] || 0, behavior: "instant"});
  }
  if (previous && previous.dataset.viewPane !== viewName && window.LixityMotion) {
    window.LixityMotion.view(document.querySelector('.view-pane.active'));
  }
}

function checkUrlHashView(event) {
  if (event && event.newURL !== window.location.href) return;
  var hash = window.location.hash;
  if (!hash) return;
  if (hash.startsWith("#view-")) {
    var v = hash.replace("#view-", "");
    if (["research", "analysis", "project"].includes(v)) {
      switchActiveView(v, false, true);
      return;
    }
  }
  var id;
  try { id = decodeURIComponent(hash.slice(1)); } catch (_) { return; }
  var target = document.getElementById(id);
  if (!target) return;
  revealStyleTarget(target);
  if (target.classList.contains("ptext")) {
    var chip = document.querySelector('.chip[data-target="' + target.id + '"]');
    if (chip) toggleParagraph(chip, true, true);
  }
  var parentPane = target.closest(".view-pane");
  if (parentPane && parentPane.dataset.viewPane) {
    switchActiveView(parentPane.dataset.viewPane, false, true);
    var revision = workspaceNavigationRevision;
    requestAnimationFrame(function () {
      if (window.location.hash === hash && workspaceNavigationRevision === revision) scrollAndFlash(target);
    });
  }
}

document.addEventListener("click", function(event) {
  var viewTab = event.target.closest(".view-nav-tab[data-view]");
  if (viewTab) {
    switchActiveView(viewTab.dataset.view, true);
    return;
  }
  var switchBtn = event.target.closest("[data-switch-view]");
  if (switchBtn) {
    var hadFocus = switchBtn.contains(document.activeElement);
    switchActiveView(switchBtn.dataset.switchView);
    // A control inside the previous view can disappear during navigation.
    // Preserve any destination focus established by a view-change handler.
    var hidden = !switchBtn.isConnected || !switchBtn.getClientRects().length ||
      getComputedStyle(switchBtn).visibility === "hidden";
    var focused = document.activeElement;
    if (hadFocus && hidden && (!focused || focused === document.body || focused === switchBtn ||
        !focused.isConnected || !focused.getClientRects().length)) {
      var activeTab = document.querySelector('.view-nav-tab.active[aria-selected="true"]');
      if (activeTab && activeTab.getClientRects().length) activeTab.focus({preventScroll: true});
    }
    return;
  }
});

window.addEventListener("hashchange", checkUrlHashView);

if (window.location.hash) {
  checkUrlHashView();
} else if (!document.body.hasAttribute("data-demo-entry")) {
  switchActiveView(projectPreference("lixity_active_view"));
}
function researchErrorMessage(result, fallback) {
  var text = (result && result.message) || fallback;
  if (text === "Research project not initialized") return uiLabel("research_not_initialized");
  return text;
}
window.LixityWorkspaceReader = {
  label: uiLabel, read: researchApiGet, switchView: switchActiveView,
  errorText: researchErrorMessage,
  contextToken: researchContextToken, enhanceDossier: enhanceResearchDossierClaims,
  renderDossier: function(detail) { return researchDossierDetailHtml(detail, true); }
};
(function () {
  var navigation = document.querySelector(".view-navigation");
  if (!navigation) return;
  var desktop = window.matchMedia("(min-width: 1100px)");
  function orientation() { navigation.setAttribute("aria-orientation", desktop.matches ? "vertical" : "horizontal"); }
  orientation();
  desktop.addEventListener("change", orientation);
  initKeyboardTabs(navigation, window.LixitySite.readOnly ? "[data-view]:not([data-requires-write]):not([data-requires-live])" : "[data-view]", false);
})();
initKeyboardTabs(document.getElementById("research-tabs"), window.LixitySite.readOnly ? "[data-rtab]:not([data-requires-live])" : "[data-rtab]", true);
document.querySelectorAll(".modal-tabs").forEach(function(container) {
  initKeyboardTabs(container, window.LixitySite.readOnly ? '[role="tab"]:not([data-requires-write])' : '[role="tab"]', false);
});

window.LixityManuscriptLinks = {
  label: uiLabel, countFormat: uiCountFormat, read: researchApiGet, post: researchApiPost,
  contextToken: researchContextToken,
  errorText: researchErrorMessage,
  text: function(panel) { return paragraphContent[panel.id] && paragraphContent[panel.id][0]; },
  findParagraph: function(anchor) {
    if (!anchor || !Number.isSafeInteger(anchor.start_line) || anchor.start_line < 1 ||
        !Number.isSafeInteger(anchor.end_line) || anchor.end_line < anchor.start_line ||
        typeof anchor.paragraph_sha256 !== "string" || !/^[a-f0-9]{64}$/.test(anchor.paragraph_sha256)) return null;
    var matches = document.querySelectorAll('#chapters .ptext[data-start="' + anchor.start_line +
      '"][data-end="' + anchor.end_line + '"][data-paragraph-sha256="' + anchor.paragraph_sha256 + '"]');
    return matches.length === 1 ? matches[0] : null;
  },
  navigate: function(panel) {
    switchActiveView("analysis");
    setPassageScrollMargin(panel);
    var action = document.createElement("button");
    action.dataset.reviewPassage = "";
    action.dataset.line = panel.dataset.start;
    action.dataset.target = panel.id;
    activate(action);
  },
  marks: function(panel, spans) {
    var previous = manuscriptParagraphMarks[panel.id] || [];
    var unchanged = previous.length === spans.length && previous.every(function(span, index) {
      return span.start === spans[index].start && span.end === spans[index].end;
    });
    manuscriptParagraphMarks[panel.id] = spans;
    if (unchanged) return;
    var paragraph = panel.querySelector(".ptext-inner > p");
    if (paragraph) renderParagraphText(paragraph, paragraph.dataset.searchQuery || "");
  }
};


// Analysis uses the same active-section presentation as accepted dossier renders.
(function initAnalysisSections() {
  if (!window.LixitySectionNavigation) return;
  var host = document.getElementById("view-pane-analysis") || document.body;
  var topNav = document.getElementById("analysis-sections");
  if (topNav) window.LixitySectionNavigation.mount(topNav, {host: host, horizontal: true});
  var outlineNav = document.getElementById("analysis-outline-nav");
  if (outlineNav) window.LixitySectionNavigation.mount(outlineNav, {host: host, horizontal: false});
})();

// Navigation width belongs to the reader, never to a context panel.
(function () {
  var toggle = document.getElementById("workspace-navigation-toggle");
  var content = document.getElementById("workspace-navigation-content");
  if (!toggle || !content) return;
  var destinations = content.parentElement.querySelector(".view-navigation");
  var desktop = window.matchMedia("(min-width: 1100px)");
  var projectHeader = content.querySelector(".project-header");
  var metadata = projectHeader && projectHeader.querySelector(".project-meta");
  var actions = content.querySelector("#project-actions > .workspace-bar");
  function placeMetadata() {
    if (!metadata || !actions || document.body.dataset.readOnly === "true") return;
    if (desktop.matches) projectHeader.appendChild(metadata);
    else actions.prepend(metadata);
  }
  desktop.addEventListener("change", placeMetadata);
  placeMetadata();
  var manualCollapsed = false;
  var toggleFocused = false;
  document.addEventListener("focusin", function(event) { toggleFocused = event.target === toggle; });
  document.body.classList.add("has-workspace-navigation");
  toggle.setAttribute("aria-controls", content.id);
  function update() {
    var collapsed = desktop.matches && manualCollapsed;
    var changed = document.body.classList.contains("navigation-collapsed") !== collapsed;
    if (collapsed && content.contains(document.activeElement)) toggle.focus({preventScroll: true});
    content.hidden = collapsed;
    document.body.classList.toggle("navigation-collapsed", collapsed);
    toggle.setAttribute("aria-expanded", String(!collapsed));
    var text = uiLabel(collapsed ? "navigation_expand" : "navigation_collapse");
    toggle.setAttribute("aria-label", text); toggle.title = text;
    // A CSS breakpoint may blur the disappearing control before matchMedia's
    // change callback runs. Retain its last explicit focus until another target.
    if (!desktop.matches && toggleFocused) {
      var selected = destinations && destinations.querySelector('[data-view][aria-selected="true"]');
      if (selected) selected.focus({preventScroll: true});
    }
    if (changed) window.dispatchEvent(new Event("resize"));
  }
  toggle.addEventListener("click", function() {
    var reader = window.LixityReader;
    var anchor = reader && reader.captureForRestore();
    manualCollapsed = !manualCollapsed;
    update();
    if (anchor) reader.restore(anchor);
  });
  desktop.addEventListener("change", update);
  update();
})();

// One native operational view; project content stays in its own scoped routes.
(function() {
  var open = document.getElementById("runtime-open"), modal = document.getElementById("modal-runtime");
  if (!open || !modal || !API) return;
  var content = document.getElementById("runtime-content"), status = document.getElementById("runtime-status"), revision = 0;
  function section(key) {
    var group = document.createElement("section"), title = document.createElement("h4");
    group.className = "runtime-section"; title.textContent = uiLabel(key);
    group.appendChild(title); content.appendChild(group); return group;
  }
  async function refresh() {
    var serial = ++revision; status.dataset.state = "loading"; status.textContent = "…";
    try {
      var response = await window.LixityComponents.request(API + "/runtime"), data = await response.json();
      if (!response.ok || !data.ok) throw new Error(data.message || uiLabel("runtime_unavailable"));
      if (serial !== revision || !modal.open) return;
      content.replaceChildren(); status.dataset.state = "ready"; status.textContent = uiLabel("runtime_status_updated");
      var workers = section("runtime_workers"), targets = document.createElement("dl");
      targets.className = "runtime-targets";
      var serviceScope = document.createElement("p");
      serviceScope.className = "ctl-note"; serviceScope.id = "runtime-services-scope";
      serviceScope.textContent = uiLabel("runtime_services_scope"); workers.appendChild(serviceScope);
      data.audio.targets.forEach(function(target) {
        var row = document.createElement("div"), title = document.createElement("dt"), value = document.createElement("dd");
        var statePill = document.createElement("span");
        row.className = "runtime-target";
        title.textContent = (target.service_name ? target.service_name + " · " : "") + uiLabel("speech_target_" + target.target);
        statePill.className = "runtime-state-pill"; statePill.dataset.state = String(target.state || "");
        statePill.textContent = uiLabel("runtime_" + target.state);
        value.appendChild(statePill);
        var model = document.createElement("div");
        model.textContent = uiLabel("runtime_model") + ": " +
          (typeof target.model === "string" && target.model.trim() ? target.model : uiLabel("runtime_model_unknown"));
        value.appendChild(model); row.append(title, value); targets.appendChild(row);
      }); workers.appendChild(targets);
      var queue = section("runtime_jobs");
      var jobs = document.createElement("ul");
      jobs.className = "runtime-list";
      data.audio.jobs.forEach(function(job) {
        var item = document.createElement("li");
        var jobState = document.createElement("span"), location = document.createElement("span");
        jobState.textContent = (job.state === "pending" ? uiFormat("runtime_queued", {position: job.queue_position}) :
          uiLabel("speech_state_" + ({ready:"completed", error:"failed", stale:"failed"}[job.state] || job.state))) + " · ";
        location.className = "runtime-job-location";
        location.textContent = uiLabel("runtime_job_location_unknown");
        item.append(jobState, location);
        if (typeof job.diagnostic_id === "string" && /^[0-9a-f]{16}$/.test(job.diagnostic_id)) {
          var diagnostic = document.createElement("code");
          diagnostic.className = "runtime-job-diagnostic";
          diagnostic.textContent = uiLabel("runtime_diagnostic_id") + ": " + job.diagnostic_id;
          item.appendChild(diagnostic);
        }
        jobs.appendChild(item);
      });
      if (!jobs.children.length) {var empty = document.createElement("li"); empty.className = "runtime-empty"; empty.textContent = uiLabel("runtime_empty"); jobs.appendChild(empty);}
      queue.appendChild(jobs);
      var diagnosticsHint = document.createElement("p");
      diagnosticsHint.className = "ctl-note";
      diagnosticsHint.textContent = uiLabel("runtime_audio_diagnostics_hint");
      queue.appendChild(diagnosticsHint);
      var workspaces = section("runtime_workspaces");
      var projects = document.createElement("ul");
      projects.className = "runtime-list";
      data.workspaces.forEach(function(project) {
        if (!/^\/w\/[a-f0-9]{32}\/$/.test(project.url)) return;
        var item = document.createElement("li"), link = document.createElement("a");
        link.href = project.url; link.textContent = project.title;
        if (location.pathname === project.url) link.setAttribute("aria-current", "page");
        var controls = document.createElement("div"); controls.className = "row runtime-workspace-row"; controls.appendChild(link); item.appendChild(controls);
        if (project.closable) {
          var close = document.createElement("button"); close.type = "button"; close.className = "ctl";
          close.textContent = uiLabel("modal_close"); close.setAttribute("aria-label", close.textContent + " · " + project.title);
          close.addEventListener("click", async function() {
            close.disabled = true;
            try {
              var result = await window.LixityComponents.request(API + "/workspace-close", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({id:project.id})});
              var value = await result.json(); if (!result.ok || !value.ok) throw new Error(value.message);
              if (location.pathname === project.url) location.assign("/"); else refresh();
            } catch (error) {status.dataset.state = "error"; status.textContent = error.message; close.disabled = false;}
          }); controls.appendChild(close);
        }
        projects.appendChild(item);
      });
      if (!projects.children.length) {var emptyProjects = document.createElement("li"); emptyProjects.className = "runtime-empty"; emptyProjects.textContent = uiLabel("runtime_empty"); projects.appendChild(emptyProjects);}
      workspaces.appendChild(projects);
    } catch (error) {
      if (serial === revision && modal.open) { content.replaceChildren(); status.dataset.state = "error"; status.textContent = error.message; }
    }
  }
  open.addEventListener("click", function() {modal.showModal(); refresh();});
  document.getElementById("runtime-refresh").addEventListener("click", refresh);
  modal.addEventListener("close", function() {revision++;});
})();

// Local attachment state is ephemeral. Exact version metadata is supplied only
// by dossier reads; ordinary source/claim/decision Markdown stays inert.
(function () {
  "use strict";
  var uuid = "urn:uuid:[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}";
  var target = new RegExp("^lixity:image/(" + uuid + ")/(" + uuid + ")$");
  var mediaTarget = new RegExp("^lixity:media/(" + uuid + ")/(" + uuid + ")$");
  var mediaTypes = ["application/pdf", "video/mp4", "video/webm"];
  var reads = new Map();
  var replacements = new WeakMap();
  var mediaSequence = 0;
  var state = {generation: 0, pending: false, bytes: null, url: null, current: null, review: null};
  var dialog, form;
  var label = window.LixityComponents.scopedLabel("image_", {close: "modal_close", cancel: "modal_cancel", permission: "research_retention", source_title: "research_source_title"});
  function safe(value) { return window.LixityComponents.escapeAttr(value); }
  function limits() {
    try { return JSON.parse(document.body.dataset.imageLimits || "{}"); } catch (_) { return {}; }
  }
  function capable(media) {
    var bounds = limits();
    return (media ? document.body.dataset.dossierMediaCapable === "true" && bounds.media_bytes > 0 :
      document.body.dataset.dossierImageCapable === "true" && bounds.bytes > 0 && bounds.pixels > 0) &&
      bounds.alt > 0 && bounds.caption > 0;
  }
  function escaped(text, offset) {
    var start = offset - 1;
    while (start >= 0 && text[start] === "\\") start--;
    return (offset - start - 1) % 2 === 1;
  }
  // Match the backend's code mask, including tilde fences, indented code and
  // equal-length inline backtick runs. This is a resolver, not a new renderer.
  function codeMask(text) {
    var chars = text.split(""), fence = null, offset = 0;
    (text.match(/[^\r\n]*(?:\r\n|\r|\n|$)/g) || []).forEach(function(line) {
      var content = line.replace(/[\r\n]+$/, "");
      var delimiter = content.match(/^ {0,3}(`{3,}|~{3,})(.*)$/);
      var masked = Boolean(fence) || /^(    |\t)/.test(line);
      if (fence) {
        if (delimiter && delimiter[1][0] === fence[0] && delimiter[1].length >= fence[1] && !delimiter[2].trim()) fence = null;
      } else if (delimiter && (delimiter[1][0] !== "`" || delimiter[2].indexOf("`") === -1)) {
        fence = [delimiter[1][0], delimiter[1].length]; masked = true;
      }
      if (masked) for (var n = offset; n < offset + content.length; n++) chars[n] = " ";
      offset += line.length;
    });
    var maskedText = chars.join(""), runs = Array.from(maskedText.matchAll(/`+/g));
    for (var i = 0; i < runs.length; i++) {
      if (escaped(maskedText, runs[i].index)) continue;
      var end = i + 1;
      while (end < runs.length && runs[end][0] !== runs[i][0]) end++;
      if (end === runs.length) continue;
      for (var p = runs[i].index; p < runs[end].index + runs[end][0].length; p++) {
        if (chars[p] !== "\r" && chars[p] !== "\n") chars[p] = " ";
      }
      i = end;
    }
    return chars.join("");
  }
  function imageUrl(image, context, media) {
    if (!image || image.project_id !== context.project_id || image.availability !== "available" ||
        !(media ? mediaTypes : ["image/png", "image/jpeg"]).includes(image.media_type)) return null;
    var pin = target.exec("lixity:image/" + image.source_id + "/" + image.source_version_id);
    if (!pin) return null;
    var url = window.LixitySite.snapshotEndpoint(media ? "research/media" : "research/image", {
      project_id: context.project_id, source_id: pin[1], version_id: pin[2]
    });
    return window.LixitySite.readOnly ? window.LixitySite.resourceUrl(url) : (document.body.dataset.api || "/api").replace(/\/api$/, "") + url;
  }
  function sourceContextHtml(image, collapsed) {
    if (!image || !image.context) return "";
    var note = image.context.provenance_note, origin = image.context.origin_url;
    var html = note ? '<p class="ctl-note">' + safe(note) + '</p>' : "";
    if (origin) {
      try {
        var parsed = new URL(origin);
        if (["http:", "https:"].includes(parsed.protocol)) html += '<p class="ctl-note"><a href="' + safe(origin) +
          '" target="_blank" rel="noopener noreferrer nofollow">' + safe(label("source_link")) + '</a></p>';
      } catch (_) { /* Unverified metadata stays text and never initiates a fetch. */ }
    }
    return html && collapsed ? '<details class="dossier-image-source-context"><summary>' +
      safe(uiLabel("research_source_context")) + '</summary>' + html + '</details>' : html;
  }
  function figure(alt, pin, context, media) {
    var image = ((media ? context.media : context.images) || []).find(function(item) {
      return item.source_id === pin[1] && item.source_version_id === pin[2];
    });
    var url = imageUrl(image, context, media);
    if (!url) {
      var status = image && image.project_id === context.project_id ? image.availability : "missing";
      if (!["withdrawn", "purged", "missing"].includes(status)) status = "unavailable";
      return '<figure class="ui-surface-frame dossier-image dossier-image-unavailable"><figcaption><strong>' + safe(alt || label("attachment")) +
        '</strong><p>' + safe(media ? uiLabel("media_" + (status === "unavailable" ? "missing" : status)) : label(status)) + '</p>' +
        (image && image.project_id === context.project_id && image.reason ? '<p class="ctl-note">' + safe(image.reason) + '</p>' : '') +
        (image && image.project_id === context.project_id ? sourceContextHtml(image) : '') +
        '</figcaption></figure>';
    }
    if (media) {
      var video = image.media_type.startsWith("video/");
      var audio = image.media_type.startsWith("audio/");
      var player = video
        ? '<video controls preload="none" playsinline aria-label="' + safe(alt || image.title) + '" src="' + safe(url) + '"></video>'
        : (audio
            ? '<audio controls preload="none" class="media-player" aria-label="' + safe(alt || image.title) + '" src="' + safe(url) + '"></audio>'
            : '<div class="dossier-document-type">PDF</div>');
      return '<figure class="ui-surface-frame dossier-image dossier-retained-media">' + player +
        '<figcaption><strong>' + safe(image.title || alt || uiLabel("media_add")) +
        '</strong><p class="ctl-note">' + safe(alt) + '</p><a class="ctl" download href="' + safe(url) +
        '">' + safe(uiLabel("media_download")) + '</a>' +
        (video || audio ? '<p class="ctl-note">' + safe(uiLabel("media_playback")) + '</p>' : '') +
        sourceContextHtml(image, true) + '</figcaption></figure>';
    }
    var dimensions = Number.isSafeInteger(image.width) && image.width > 0 &&
      Number.isSafeInteger(image.height) && image.height > 0
      ? ' width="' + image.width + '" height="' + image.height + '"' : '';
    return '<figure class="ui-surface-frame dossier-image"><button type="button" class="dossier-image-enlarge" data-dossier-enlarge aria-label="' +
      safe(label("enlarge") + (alt ? ": " + alt : "")) + '"><img src="' + safe(url) + '" alt="' + safe(alt) +
      '"' + dimensions + ' loading="lazy" decoding="async"></button><figcaption>' + safe(image.title || alt || label("attachment")) +
      ' <span class="ctl-note">' + safe(label("retained")) + '</span>' + sourceContextHtml(image, true) + '</figcaption></figure>';
  }
  function sourcePreviewHtml(detail, projectId) {
    if (!detail || !projectId || !["image/png", "image/jpeg"].concat(mediaTypes).includes(detail.media_type)) return "";
    var media = mediaTypes.includes(detail.media_type);
    var pin = target.exec("lixity:image/" + detail.id + "/" + detail.version_id);
    if (!pin) return "";
    var image = {project_id: projectId, source_id: detail.id, source_version_id: detail.version_id,
      availability: "available", media_type: detail.media_type, title: detail.title};
    image.context = detail.context;
    return figure(detail.title || label("attachment"), pin, {project_id: projectId, images: [image], media: [image]}, media);
  }
  // Recognize bounded, single-line inline image syntax without resolving its
  // destination. The backend uses the same boundaries for explicit replacement.
  function inlineReferences(text) {
    var starts = /!\[((?:\\[^\r\n]|[^\]\\\r\n])*)\]\(/g, match, refs = [], masked = codeMask(text);
    while ((match = starts.exec(text))) {
      if (masked[match.index] !== "!" || escaped(text, match.index)) continue;
      var depth = 1, angle = false, quote = null, end = starts.lastIndex;
      for (; end < text.length && !/[\r\n]/.test(text[end]); end++) {
        var character = text[end];
        if (character === "\\") { end++; continue; }
        if (quote) { if (character === quote) quote = null; continue; }
        if (angle) { if (character === ">") angle = false; continue; }
        if (character === "<" && !text.slice(starts.lastIndex, end).trim()) { angle = true; continue; }
        if ((character === '"' || character === "'") && /\s/.test(text[end - 1])) { quote = character; continue; }
        if (character === "(") depth++;
        if (character === ")" && --depth === 0) break;
      }
      if (depth || quote || angle) continue;
      var rawDestination = text.slice(starts.lastIndex, end), destination = rawDestination.trim();
      refs.push({start: match.index, end: end + 1, marker: text.slice(match.index, end + 1),
        alt: match[1].replace(/\\([\\\[\]])/g, "$1"), destination: destination, rawDestination: rawDestination});
      starts.lastIndex = end + 1;
    }
    return refs;
  }
  function ordinary(reference) { return !/^<?lixity:/i.test(reference.destination); }
  function canReplace(detail, marker) {
    var body = detail && typeof detail.body === "string" ? detail.body : "";
    if (!marker || !body) return false;
    var known = replacements.get(detail);
    if (!known || known.body !== body) {
      known = {body: body, markers: new Set(inlineReferences(body).filter(ordinary).map(function(reference) { return reference.marker; }))};
      replacements.set(detail, known);
    }
    var first = body.indexOf(marker);
    return known.markers.has(marker) && first !== -1 && body.indexOf(marker, first + marker.length) === -1;
  }
  function unretainedFigure(reference, context) {
    var asset = context && context.local_images && context.local_images[reference.destination];
    if (typeof asset === "string" && /^assets\/images\/[a-f0-9]{64}\.(?:jpg|png)$/.test(asset)) {
      return '<figure class="dossier-image"><img loading="lazy" src="' + safe(asset) + '" alt="' +
        safe(reference.alt) + '"></figure>';
    }
    var editable = context && context.image_editable === true && !window.LixitySite.readOnly && capable() &&
      context.id && context.snapshot && context.revision && canReplace(context, reference.marker);
    return '<figure class="ui-surface-frame dossier-image dossier-image-unavailable dossier-image-unretained"><figcaption><strong>' +
      safe(reference.alt || label("attachment")) + '</strong><p>' + safe(label("not_retained")) +
      '</p>' + (editable ? '<button type="button" class="ctl" data-dossier-replace-image="' +
      safe(context.id) + '" data-image-reference="' + safe(reference.marker) + '" data-image-alt="' + safe(reference.alt) + '">' +
      safe(label("import")) + '</button>' : '') +
      '<details class="dossier-image-reference"><summary>' + safe(label("reference_details")) +
      '</summary><code class="dossier-image-destination">' + safe(reference.destination) + '</code><p class="ctl-note">' +
      safe(label("import_hint")) + '</p></details></figcaption></figure>';
  }
  function prepareMarkdown(raw, context) {
    var text = String(raw || ""), html = [];
    // A per-render token cannot collide with hostile manuscript placeholders.
    var token = "LIXITYIMAGE" + Array.from(crypto.getRandomValues(new Uint32Array(4))).join("") + "TOKEN";
    var pieces = [], end = 0;
    inlineReferences(text).forEach(function(reference) {
      var pin = target.exec(reference.rawDestination), mediaPin = mediaTarget.exec(reference.rawDestination), rendered;
      if (pin && context && context.project_id && Array.isArray(context.images)) rendered = figure(reference.alt, pin, context);
      else if (mediaPin && context && context.project_id && Array.isArray(context.media)) rendered = figure(reference.alt, mediaPin, context, true);
      else if (context && ordinary(reference)) rendered = unretainedFigure(reference, context);
      if (!rendered) return;
      pieces.push(text.slice(end, reference.start), token + html.length + "END");
      html.push(rendered); end = reference.end;
    });
    pieces.push(text.slice(end));
    return {text: pieces.join(""), html: html, token: token};
  }
  function restoreMarkdown(html, prepared) {
    prepared.html.forEach(function(figureHtml, index) {
      var token = prepared.token + index + "END";
      html = html.replace("<p>" + token + "</p>", function() { return figureHtml; })
        .replace(token, function() { return figureHtml; });
    });
    return html;
  }
  function addOverview(folder) {
    var body = folder.querySelector(".research-dossier-body-rendered");
    if (!body) return;
    var figures = body.querySelectorAll(".dossier-image");
    if (!figures.length) return;
    var overview = document.createElement("details"), summary = document.createElement("summary"), list = document.createElement("ul");
    overview.className = "dossier-media-overview";
    summary.textContent = uiCountFormat("image_media", figures.length);
    overview.append(summary, list);
    var heading = "";
    body.querySelectorAll("h1, h2, h3, h4, h5, h6, .dossier-image").forEach(function(node) {
      if (!node.matches(".dossier-image")) { heading = node.textContent; return; }
      var location = heading;
      var image = node.querySelector("img"), caption = node.querySelector("figcaption");
      var name = image && image.alt || caption && caption.firstChild.textContent || label("attachment");
      node.id = "dossier-media-" + (++mediaSequence); node.tabIndex = -1;
      var item = document.createElement("li"), link = document.createElement("a");
      link.href = "#" + node.id; link.dataset.dossierMediaTarget = node.id;
      if (image && image.src) {
        var thumb = document.createElement("img");
        thumb.src = image.src;
        thumb.alt = "";
        thumb.className = "dossier-media-thumb";
        link.appendChild(thumb);
      }
      var title = document.createElement("span");
      title.className = "dossier-media-name";
      title.textContent = name;
      link.appendChild(title);
      if (location) {
        var sectionName = document.createElement("span");
        sectionName.className = "dossier-media-section";
        sectionName.textContent = location;
        link.appendChild(sectionName);
      }
      item.appendChild(link); list.appendChild(item);
    });
    body.closest(".research-dossier-body-wrap").before(overview);
  }
  function actionsHtml(detail) {
    if ((!capable() && !capable(true)) || !detail || !detail.id || !detail.project_id || !detail.snapshot || !detail.revision) return "";
    reads.set(detail.id, detail);
    return '<div class="row dossier-image-actions">' + (capable() ? '<button type="button" class="ctl" data-dossier-add-image="' +
      safe(detail.id) + '">' + safe(label("add")) + '</button>' : '') +
      (capable(true) ? '<button type="button" class="ctl" data-dossier-add-media="' +
      safe(detail.id) + '">' + safe(uiLabel("media_add")) + '</button>' : '') + '</div>';
  }
  function field(id) { return document.getElementById("dossier-image-" + id); }
  function status(message, error) {
    window.LixityComponents.setStatus(field("status"), message, error ? "err" : "");
  }
  function releasePreview() {
    if (state.url) URL.revokeObjectURL(state.url);
    state.url = null; state.bytes = null; state.file = null;
    if (field("preview")) field("preview").replaceChildren();
  }
  function updateSave() {
    field("save").disabled = state.pending || !state.bytes || !field("alt").value.trim() ||
      !field("retention").checked || Boolean(state.conflict) ||
      Boolean(state.replaceReference && !canReplace(state.current, state.replaceReference));
  }
  function setBusy(busy) {
    state.pending = busy;
    form.setAttribute("aria-busy", String(busy));
    form.querySelectorAll("input, textarea, select, button").forEach(function(control) { control.disabled = busy; });
    dialog.querySelector("[data-image-close]").disabled = busy;
    if (!busy) {
      field("section").disabled = Boolean(state.replaceReference);
      field("accept-current").disabled = !state.review; updateSave();
    }
  }
  function makeDialog() {
    if (dialog) return;
    var bounds = limits();
    dialog = document.createElement("dialog");
    dialog.id = "modal-dossier-image"; dialog.className = "lixity-modal";
    dialog.setAttribute("aria-labelledby", "dossier-image-title");
    dialog.innerHTML = '<div class="modal-card"><div class="modal-header"><h3 id="dossier-image-title">' + safe(label("add")) +
      '</h3><button type="button" class="modal-close" data-image-close title="' + safe(label("close")) + '" aria-keyshortcuts="Escape" aria-label="' + safe(label("close")) + '">×</button></div>' +
      '<form id="dossier-image-form" class="modal-body"><p id="dossier-image-target" class="ctl-note"></p>' +
      '<p id="dossier-image-replacement" class="ctl-note" hidden><strong>' + safe(label("replace")) + '</strong><code></code></p>' +
      '<label class="form-label" for="dossier-image-file">' + safe(label("file")) + '</label><input class="ctl" id="dossier-image-file" type="file" accept="image/png,image/jpeg,.png,.jpg,.jpeg">' +
      '<p class="ctl-note">' + safe(uiFormat("image_limits", {bytes: bounds.bytes / 1048576, pixels: bounds.pixels / 1000000})) + '</p><div id="dossier-image-preview" aria-live="polite"></div>' +
      '<label class="form-label" for="dossier-image-alt">' + safe(label("alt")) + '</label><input class="ctl" id="dossier-image-alt" type="text" required maxlength="' + bounds.alt + '">' +
      '<details id="dossier-image-options" class="research-form-options"><summary>' + safe(uiLabel("optional_details")) + '</summary>' +
      '<label class="form-label" for="dossier-image-caption">' + safe(label("caption")) + '</label><textarea class="ctl" id="dossier-image-caption" rows="3" maxlength="' + bounds.caption + '"></textarea>' +
      '<label class="form-label" for="dossier-image-source-title">' + safe(label("source_title")) + '</label><input class="ctl" id="dossier-image-source-title" type="text">' +
      '<label class="form-label" for="dossier-image-origin">' + safe(uiLabel("ctx_origin_url")) + '</label><input class="ctl" id="dossier-image-origin" type="url" maxlength="' + bounds.url + '">' +
      '<label class="form-label" for="dossier-image-note">' + safe(uiLabel("ctx_provenance_note")) + '</label><textarea class="ctl" id="dossier-image-note" rows="3" maxlength="' + bounds.note + '"></textarea>' +
      '<label class="form-label" for="dossier-image-section">' + safe(label("location")) + '</label><select class="ctl" id="dossier-image-section"></select></details>' +
      '<label class="form-checkbox"><input id="dossier-image-retention" type="checkbox" required><span>' + safe(label("permission")) + '</span></label>' +
      '<div id="dossier-image-status" class="ctl-status" role="status" aria-live="polite"></div>' +
      '<div id="dossier-image-conflict" hidden><button type="button" class="ctl" id="dossier-image-review">' + safe(label("review")) + '</button>' +
      '<div id="dossier-image-current"></div><button type="button" class="ctl" id="dossier-image-accept-current" hidden>' + safe(label("accept_current")) + '</button></div>' +
      '<div class="modal-actions"><button type="button" class="ctl" data-image-close aria-keyshortcuts="Escape">' + safe(label("cancel")) + '</button><button type="submit" class="ctl primary" id="dossier-image-save" disabled>' + safe(label("save")) + '</button></div></form></div>';
    document.body.appendChild(dialog); form = field("form");
    dialog.addEventListener("cancel", function(event) { if (state.pending) event.preventDefault(); });
    dialog.addEventListener("close", function() {
      if (dialog.open) return;
      state.generation++; releasePreview(); state.current = null; state.review = null;
      if (state.trigger && state.trigger.isConnected) state.trigger.focus();
    });
    dialog.querySelectorAll("[data-image-close]").forEach(function(button) { button.addEventListener("click", function() { if (!state.pending) dialog.close(); }); });
    field("file").addEventListener("change", selectFile);
    form.addEventListener("dragover", function(event) {
      event.preventDefault();
      form.classList.add("dragover");
    });
    form.addEventListener("dragleave", function(event) {
      if (!form.contains(event.relatedTarget)) form.classList.remove("dragover");
    });
    form.addEventListener("drop", function(event) {
      event.preventDefault();
      form.classList.remove("dragover");
      if (event.dataTransfer && event.dataTransfer.files && event.dataTransfer.files.length) {
        field("file").files = event.dataTransfer.files;
        selectFile();
      }
    });
    form.addEventListener("input", updateSave);
    form.addEventListener("submit", saveAttachment);
    field("review").addEventListener("click", reviewCurrent);
    field("accept-current").addEventListener("click", function() {
      if (!state.review || state.pending || state.replaceReference && !canReplace(state.review, state.replaceReference)) return;
      state.current = state.review; state.conflict = false; field("conflict").hidden = true;
      populateSections(state.current);
      status(label("reviewed")); updateSave();
    });
  }
  function populateSections(detail) {
    var select = field("section"), previous = select.value;
    select.replaceChildren(new Option(label("end"), ""));
    (Array.isArray(detail.editable_sections) ? detail.editable_sections : []).forEach(function(title) {
      if (typeof title === "string" && title) select.add(new Option(title, title));
    });
    if (Array.from(select.options).some(function(option) { return option.value === previous; })) select.value = previous;
  }
  function openAttachment(detail, trigger, replacement, media) {
    if (!capable(media) || state.pending || !detail || dialog && dialog.open) return;
    makeDialog(); form.reset(); releasePreview(); state.generation++;
    state.current = detail; state.trigger = trigger || document.activeElement; state.review = null; state.conflict = false;
    state.media = media === true && document.body.dataset.dossierMediaCapable === "true";
    dialog.querySelector("#dossier-image-title").textContent = state.media ? uiLabel("media_add") : label("add");
    field("file").accept = state.media ? "application/pdf,video/mp4,video/webm,.pdf,.mp4,.webm" : "image/png,image/jpeg,.png,.jpg,.jpeg";
    dialog.querySelector('[for="dossier-image-file"]').textContent = state.media ? uiLabel("media_file") : label("file");
    dialog.querySelector('[for="dossier-image-alt"]').textContent = state.media ? uiLabel("media_description") : label("alt");
    field("save").textContent = state.media ? uiLabel("media_save") : label("save");
    field("file").nextElementSibling.textContent = state.media ? uiLabel("media_limits") :
      uiFormat("image_limits", {bytes: limits().bytes / 1048576, pixels: limits().pixels / 1000000});
    state.replaceReference = replacement && replacement.marker || null;
    field("replacement").hidden = !state.replaceReference;
    field("replacement").querySelector("code").textContent = state.replaceReference || "";
    if (replacement) field("alt").value = replacement.alt || "";
    field("target").textContent = window.LixityComponents.recordLabel(detail, window.LixityComponents.recordLabel(detail.record, uiLabel("research_name_unavailable_dossier")));
    field("conflict").hidden = true; field("accept-current").hidden = true; field("current").replaceChildren();
    populateSections(detail); status(""); setBusy(false); dialog.showModal(); field("file").focus();
  }
  function preflight(bytes, filename) {
    var view = new DataView(bytes), data = new Uint8Array(bytes), bounds = limits(), width, height, type;
    if (!data.length || data.length > bounds.bytes) throw new Error(label("invalid"));
    if (data.length >= 33 && [137,80,78,71,13,10,26,10].every(function(value, index) { return data[index] === value; }) &&
        view.getUint32(8) === 13 && String.fromCharCode.apply(null, data.slice(12,16)) === "IHDR") {
      width = view.getUint32(16); height = view.getUint32(20); type = "image/png";
      // Bound the container scan before decoding: animation frames may multiply
      // memory beyond the static header's pixel count. The server checks CRCs.
      var chunkOffset = 8;
      while (chunkOffset + 12 <= data.length) {
        var chunkLength = view.getUint32(chunkOffset);
        if (chunkLength > data.length - chunkOffset - 12) throw new Error(label("invalid"));
        var chunkType = String.fromCharCode.apply(null, data.subarray(chunkOffset + 4, chunkOffset + 8));
        if (["acTL", "fcTL", "fdAT"].includes(chunkType)) throw new Error(label("invalid"));
        chunkOffset += chunkLength + 12;
        if (chunkType === "IEND") break;
      }
      if (chunkOffset !== data.length) throw new Error(label("invalid"));
    } else if (data[0] === 255 && data[1] === 216) {
      var offset = 2;
      while (offset + 4 <= data.length) {
        if (data[offset++] !== 255) throw new Error(label("invalid"));
        while (data[offset] === 255) offset++;
        var marker = data[offset++];
        if (marker === 217 || marker === 218) break;
        if (marker === 1 || marker >= 208 && marker <= 215) continue;
        if (offset + 2 > data.length) break;
        var length = view.getUint16(offset);
        if (length < 2 || offset + length > data.length) break;
        if ([192,193,194,195,197,198,199,201,202,203,205,206,207].includes(marker) && length >= 8) {
          height = view.getUint16(offset + 3); width = view.getUint16(offset + 5); type = "image/jpeg"; break;
        }
        offset += length;
      }
    }
    var suffix = /\.png$/i.test(filename) ? "image/png" : /\.jpe?g$/i.test(filename) ? "image/jpeg" : null;
    if (!type || type !== suffix || !width || !height || width * height > bounds.pixels) throw new Error(label("invalid"));
    return {width: width, height: height, type: type};
  }
  async function selectFile() {
    var generation = ++state.generation, file = field("file").files[0];
    releasePreview(); status(""); updateSave();
    if (!file) return;
    if (!file.size || file.size > (state.media ? limits().media_bytes : limits().bytes) ||
        !(state.media ? /\.(pdf|mp4|webm)$/i : /\.(png|jpe?g)$/i).test(file.name)) {
      status(state.media ? uiLabel("media_invalid") : label("invalid"), true); return;
    }
    try {
      var bytes = await file.arrayBuffer();
      if (generation !== state.generation || !dialog.open) return;
      if (state.media) {
        var type = /\.pdf$/i.test(file.name) ? "application/pdf" : /\.mp4$/i.test(file.name) ? "video/mp4" : "video/webm";
        var mediaUrl = URL.createObjectURL(new Blob([bytes], {type: type}));
        state.bytes = bytes; state.url = mediaUrl; state.file = file;
        var note = document.createElement("p"); note.className = "ctl-note";
        note.textContent = file.name + " · " + (file.size / 1048576).toFixed(2) + " MiB";
        field("preview").replaceChildren(note);
        if (type.startsWith("video/")) {
          var preview = document.createElement("video");
          preview.controls = true; preview.preload = "none"; preview.playsInline = true;
          preview.setAttribute("aria-label", uiLabel("media_description")); preview.src = mediaUrl;
          field("preview").prepend(preview);
        }
        updateSave(); return;
      }
      var info = preflight(bytes, file.name), url = URL.createObjectURL(new Blob([bytes], {type: info.type}));
      var image = new Image(); image.alt = label("preview"); image.src = url;
      try { await image.decode(); } catch (_) { URL.revokeObjectURL(url); throw new Error(label("invalid")); }
      if (generation !== state.generation || !dialog.open) { URL.revokeObjectURL(url); return; }
      if (image.naturalWidth !== info.width || image.naturalHeight !== info.height) { URL.revokeObjectURL(url); throw new Error(label("invalid")); }
      state.bytes = bytes; state.url = url; state.file = file;
      var caption = document.createElement("p"); caption.className = "ctl-note";
      caption.textContent = file.name + " · " + info.width + " × " + info.height;
      field("preview").replaceChildren(image, caption); updateSave();
    } catch (error) { if (generation === state.generation && dialog.open) { status(error.message || label("invalid"), true); updateSave(); } }
  }
  function base64(bytes) {
    var data = new Uint8Array(bytes), chunks = [];
    for (var offset = 0; offset < data.length; offset += 32768) chunks.push(String.fromCharCode.apply(null, data.subarray(offset, offset + 32768)));
    return btoa(chunks.join(""));
  }
  async function saveAttachment(event) {
    event.preventDefault();
    if (state.pending || field("save").disabled || !form.reportValidity()) return;
    var current = state.current, record = current.record || current;
    var payload = {project_id: current.project_id, dossier_id: record.id, filename: state.file.name,
      content_base64: base64(state.bytes), allow_retention: true, expected_snapshot: current.snapshot,
      expected_revision: record.revision, alt: field("alt").value.trim()};
    if (field("caption").value) payload.caption = field("caption").value;
    if (field("source-title").value.trim()) payload.title = field("source-title").value.trim();
    if (field("note").value.trim()) payload.context = {provenance_note: field("note").value.trim()};
    if (field("origin").value.trim()) {
      try { var origin = new URL(field("origin").value.trim()); if (!["https:","http:"].includes(origin.protocol)) throw new Error(); }
      catch (_) { status(label("invalid_origin"), true); return; }
      payload.origin_url = field("origin").value.trim();
    }
    if (state.replaceReference) payload.replace_reference = state.replaceReference;
    else if (field("section").value) payload.section = field("section").value;
    setBusy(true); status(state.media ? uiLabel("form_saving") : label("saving"));
    var result;
    try { result = await researchApiPost(state.media ? "research-dossier-media" : "research-dossier-image", payload); }
    catch (_) { result = {ok: false, message: label("failed")}; }
    if (!result.ok) {
      state.conflict = result.http_status === 409;
      status(state.conflict ? label("conflict") : result.message || label("failed"), true);
      field("conflict").hidden = !state.conflict; state.review = null; field("accept-current").hidden = true;
      setBusy(false); return;
    }
    setBusy(false); dialog.close();
    document.dispatchEvent(new CustomEvent("lixity:dossier-image-saved", {detail: result}));
  }
  async function reviewCurrent() {
    if (state.pending || !state.current) return;
    var current = state.current, id = (current.record || current).id;
    setBusy(true);
    var result;
    try { result = await researchApiGet("research/dossiers?id=" + encodeURIComponent(id)); }
    catch (_) { result = {ok: false}; }
    if (result.ok && result.project_id === current.project_id) {
      var replaceMissing = state.replaceReference && !canReplace(result, state.replaceReference);
      state.review = replaceMissing ? null : result;
      field("current").innerHTML = '<p class="ctl-note">' + safe(uiFormat("research_revision_number", {revision: result.revision})) +
        '</p><div class="research-prose markdown-body">' + renderSafeMarkdown(result.body, result) + '</div>';
      field("accept-current").hidden = Boolean(replaceMissing);
      if (replaceMissing) status(label("replace_missing"), true);
    } else status(result.message || label("failed"), true);
    setBusy(false);
  }
  function enlarge(button) {
    var source = button.querySelector("img");
    if (!source || !source.complete || !source.naturalWidth || !window.LixityResearchMedia) return;
    var group = button.closest(".research-dossier-body-rendered") || button.closest(".research-prose") || button.parentElement.parentElement;
    var images = Array.from(group.querySelectorAll("[data-dossier-enlarge] img"));
    var items = images.map(function(image) {
      var caption = image.closest("figure").querySelector("figcaption");
      var parts = [], text = caption && document.createTreeWalker(caption, NodeFilter.SHOW_TEXT);
      while (text && text.nextNode()) parts.push(text.currentNode.textContent.trim());
      return {src: image.currentSrc || image.src, width: image.naturalWidth, height: image.naturalHeight,
              alt: image.alt, caption: (image.alt ? image.alt + " — " : "") + parts.filter(Boolean).join(" ")};
    });
    window.LixityResearchMedia.open(items, images.indexOf(source), button);
  }
  document.addEventListener("click", function(event) {
    var add = event.target.closest("[data-dossier-add-image]");
    if (add) openAttachment(reads.get(add.dataset.dossierAddImage), add);
    var addMedia = event.target.closest("[data-dossier-add-media]");
    if (addMedia) openAttachment(reads.get(addMedia.dataset.dossierAddMedia), addMedia, null, true);
    var replace = event.target.closest("[data-dossier-replace-image]");
    if (replace) openAttachment(reads.get(replace.dataset.dossierReplaceImage), replace,
      {marker: replace.dataset.imageReference, alt: replace.dataset.imageAlt});
    var jump = event.target.closest("[data-dossier-media-target]");
    if (jump) {
      var destination = document.getElementById(jump.dataset.dossierMediaTarget);
      if (destination && jump.closest(".research-dossier-folder").contains(destination)) {
        event.preventDefault();
        var rendered = destination.closest(".research-dossier-body-rendered");
        if (rendered && rendered.hidden) rendered.parentElement.querySelector("[data-source-toggle]").click();
        scrollAndFlash(destination); destination.focus({preventScroll: true});
      }
    }
    var button = event.target.closest("[data-dossier-enlarge]");
    if (button) enlarge(button);
  });
  document.addEventListener("error", function(event) {
    var image = event.target;
    if (image instanceof HTMLVideoElement && image.closest(".dossier-retained-media")) {
      var mediaFigure = image.closest(".dossier-retained-media");
      if (!mediaFigure.querySelector("[data-media-error]")) {
        var mediaError = document.createElement("p"); mediaError.className = "ctl-status err";
        mediaError.dataset.mediaError = ""; mediaError.textContent = uiLabel("media_playback_failed");
        mediaFigure.querySelector("figcaption").prepend(mediaError);
        if (window.LixityLog) window.LixityLog.warn("Retained video playback failed", {code: image.error && image.error.code});
      }
      return;
    }
    if (!(image instanceof HTMLImageElement) || !image.closest(".dossier-image")) return;
    var figureNode = image.closest(".dossier-image"), note = document.createElement("p");
    note.textContent = label("unavailable"); note.className = "ctl-note";
    image.closest("button").replaceWith(note); figureNode.classList.add("dossier-image-unavailable");
  }, true);
  window.LixityDossierImages = {prepareMarkdown: prepareMarkdown, restoreMarkdown: restoreMarkdown,
    actionsHtml: actionsHtml, openAttachment: openAttachment, sourcePreviewHtml: sourcePreviewHtml, addOverview: addOverview};
})();

// One geography field shared by dossier creation, revisions and saved readers.
// Coordinates are author-supplied data; the sketch uses no tiles or network API.
(function () {
  "use strict";
  var types = ["Point", "LineString", "Polygon", "unknown"];
  var transports = ["walking", "driving", "cycling", "rail", "boat", "other"];
  var maxFeatures = 200, maxCoordinates = 10000, maxImportBytes = 4 * 1024 * 1024;
  function label(key) { return uiLabel("geography_" + key); }
  function safe(value) { return escapeHtml(String(value == null ? "" : value)).replace(/"/g, "&quot;"); }
  function clone(value) { return JSON.parse(JSON.stringify(value)); }
  function length(value) { return Array.from(value).length; }
  function invalid() { return new Error(label("invalid")); }
  function position(value) {
    return Array.isArray(value) && value.length === 2 && value.every(function(n) { return typeof n === "number" && Number.isFinite(n); }) &&
      Math.abs(value[0]) <= 180 && Math.abs(value[1]) <= 90;
  }
  function validate(value) {
    if (value === null) return null;
    if (!value || value.type !== "FeatureCollection" || !Array.isArray(value.features) || value.features.length > maxFeatures ||
        Object.keys(value).some(function(key) { return !["type", "features"].includes(key); })) throw invalid();
    var count = 0;
    value.features.forEach(function(feature) {
      if (!feature || feature.type !== "Feature" || !Object.prototype.hasOwnProperty.call(feature, "geometry") ||
          Object.keys(feature).some(function(key) { return !["type", "geometry", "properties"].includes(key); })) throw invalid();
      var props = feature.properties;
      if (!props || typeof props !== "object" || Array.isArray(props) || typeof props.label !== "string" || !props.label.trim() ||
          Object.keys(props).some(function(key) { return !["label", "description", "time_period", "actors", "transport", "feature_type", "waypoint_labels"].includes(key); })) throw invalid();
      ["label", "description", "time_period", "feature_type"].forEach(function(key) {
        if (props[key] != null && (typeof props[key] !== "string" || !props[key].trim() || length(props[key]) > (key === "description" ? 4000 : 500))) throw invalid();
      });
      ["actors", "waypoint_labels"].forEach(function(key) {
        if (Object.prototype.hasOwnProperty.call(props, key) && (!Array.isArray(props[key]) || props[key].some(function(item) { return typeof item !== "string" || !length(item) || length(item) > (key === "actors" ? 100 : 500); }))) throw invalid();
      });
      if (props.actors && props.actors.length > 100) throw invalid();
      if (props.transport != null && !transports.includes(props.transport)) throw invalid();
      var geometry = feature.geometry, points = [];
      if (geometry !== null) {
        if (!geometry || !types.slice(0, 3).includes(geometry.type) || Object.keys(geometry).some(function(key) { return !["type", "coordinates"].includes(key); })) throw invalid();
        var coords = geometry.coordinates;
        if (geometry.type === "Point") points = [coords];
        else if (geometry.type === "LineString") {
          if (!Array.isArray(coords) || coords.length < 2) throw invalid();
          points = coords;
        } else {
          if (!Array.isArray(coords) || !coords.length) throw invalid();
          coords.forEach(function(ring) {
            if (!Array.isArray(ring) || ring.length < 4 || JSON.stringify(ring[0]) !== JSON.stringify(ring[ring.length - 1])) throw invalid();
            points = points.concat(ring);
          });
        }
        if (points.some(function(point) { return !position(point); })) throw invalid();
      }
      if (props.waypoint_labels && props.waypoint_labels.length &&
          (!geometry || geometry.type !== "LineString" || props.waypoint_labels.length !== geometry.coordinates.length)) throw invalid();
      count += points.length;
      if (count > maxCoordinates) throw invalid();
    });
    return clone(value);
  }
  function importGeography(value) {
    if (value?.type !== "FeatureCollection" || typeof value.name !== "string" ||
        !Array.isArray(value.features) || !value.features.every(function(feature) {
          return feature?.type === "Feature" && Number.isSafeInteger(feature.id) &&
            feature.properties && typeof feature.properties === "object" && !Array.isArray(feature.properties);
        })) return validate(value);

    // RustGIS exports layer/row metadata and represents array fields as JSON text.
    // Pass everything else to the unchanged dossier validator.
    var {name, ...collection} = value;
    collection.features = value.features.map(function(feature) {
      var {id, ...entry} = feature;
      var props = {...entry.properties};
      ["actors", "waypoint_labels"].forEach(function(key) {
        if (props[key] === null) delete props[key];
        else if (typeof props[key] === "string") props[key] = JSON.parse(props[key]);
      });
      return {...entry, properties: props};
    });
    return validate(collection);
  }
  function geometryPoints(geometry) {
    if (!geometry) return [];
    return geometry.type === "Point" ? [geometry.coordinates] : geometry.type === "LineString" ? geometry.coordinates : geometry.coordinates.flat();
  }
  function coordinateText(geometry) {
    if (!geometry) return "";
    function lines(points) { return points.map(function(point) { return point.join(", "); }).join("\n"); }
    return geometry.type === "Point" ? geometry.coordinates.join(", ") :
      geometry.type === "LineString" ? lines(geometry.coordinates) : geometry.coordinates.map(lines).join("\n\n");
  }
  function coordinateFrame(value) {
    var points = value.features.flatMap(function(feature) { return geometryPoints(feature.geometry); });
    if (!points.length) return null;
    // Place the longitude seam in the largest empty gap, so a local dateline
    // crossing stays local. This flat coordinate sketch is not a projection.
    var longitudes = points.map(function(point) { return (point[0] + 360) % 360; }).sort(function(a, b) { return a - b; });
    var start = longitudes[0], gap = -1;
    longitudes.forEach(function(lon, index) {
      var next = index + 1 < longitudes.length ? longitudes[index + 1] : longitudes[0] + 360;
      if (next - lon > gap) { gap = next - lon; start = next % 360; }
    });
    return {points: points, start: start, longitude: function(lon) { return ((lon + 360) % 360 - start + 360) % 360 + start; }};
  }
  function sketch(value, interactive) {
    var frame = coordinateFrame(value);
    if (!frame) return "";
    var points = frame.points;
    function longitude(lon) { return frame.longitude(lon) - frame.start; }
    var xs = points.map(function(point) { return longitude(point[0]); }), ys = points.map(function(point) { return point[1]; });
    var minX = Math.min.apply(null, xs), maxX = Math.max.apply(null, xs), minY = Math.min.apply(null, ys), maxY = Math.max.apply(null, ys);
    var spanX = Math.max(maxX - minX, .01), spanY = Math.max(maxY - minY, .01), scale = Math.min(560 / spanX, 250 / spanY);
    function xy(point) { return [(300 + (longitude(point[0]) - (minX + maxX) / 2) * scale).toFixed(2),
      (155 - (point[1] - (minY + maxY) / 2) * scale).toFixed(2)]; }
    var ordered = value.features.map(function(feature, index) { return {feature: feature, index: index}; });
    // A route can end at a point. Paint points last so their controls remain
    // reachable instead of being covered by the route's endpoint.
    ordered.sort(function(a, b) {
      return Number(a.feature.geometry && a.feature.geometry.type === "Point") - Number(b.feature.geometry && b.feature.geometry.type === "Point");
    });
    var shapes = ordered.map(function(entry) {
      var feature = entry.feature, index = entry.index;
      var geometry = feature.geometry;
      if (!geometry) return "";
      var name = safe((index + 1) + ". " + feature.properties.label);
      var title = '<title>' + name + '</title>';
      var attributes = interactive ? ' data-geo-select="' + index + '" tabindex="0" role="button" aria-pressed="false" aria-label="' + name + '"' : '';
      if (geometry.type === "Point") {
        var point = xy(geometry.coordinates);
        return '<g' + attributes + '>' + title + '<circle cx="' + point[0] + '" cy="' + point[1] + '" r="5"/><text x="' + (Number(point[0]) + 9) + '" y="' + (Number(point[1]) - 8) + '">' + (index + 1) + '</text></g>';
      }
      var rings = geometry.type === "Polygon" ? geometry.coordinates : [geometry.coordinates];
      var paths = rings.map(function(ring) { return ring.map(function(point, i) { return (i ? "L" : "M") + xy(point).join(" "); }).join(" ") + (geometry.type === "Polygon" ? " Z" : ""); }).join(" ");
      var anchor = xy(geometry.type === "LineString" ? geometry.coordinates[Math.floor(geometry.coordinates.length / 2)] : rings[0][0]);
      return '<g' + attributes + '>' + title + '<path class="geography-' + (geometry.type === "Polygon" ? "area" : "route") + '" d="' + paths + '" fill-rule="evenodd"/>' +
        '<text x="' + (Number(anchor[0]) + 9) + '" y="' + (Number(anchor[1]) - 8) + '">' + (index + 1) + '</text></g>';
    }).join("");
    return '<svg class="geography-sketch" viewBox="0 0 600 310" role="' + (interactive ? 'group' : 'img') + '" aria-label="' + safe(label("sketch")) + '"><title>' + safe(label("sketch")) + '</title>' + shapes + '</svg>';
  }
  function number(value, digits) {
    return Number(value).toLocaleString(document.documentElement.lang || "en", {maximumFractionDigits: digits || 0});
  }
  function distance(value) {
    // Values come from the backend summary. Do not remeasure geography here.
    return value > 0 && value < .01 ? "< " + number(.01, 2) : number(value, 2);
  }
  function routeFacts(summary) {
    if (!summary || summary.geometry_type !== "LineString" || !Number.isFinite(summary.route_length_km)) return "";
    return '<p class="ctl-note geography-route-facts">' + safe(uiFormat("geography_route_facts", {
      positions: number(summary.position_count), segments: number(summary.segment_count), distance: distance(summary.route_length_km)
    })) + '</p>';
  }
  function featureContext(feature, summary) {
    var props = feature.properties, geometry = feature.geometry;
    var meta = [label(geometry ? geometry.type : "unknown"),
      props.time_period ? label("period") + ": " + props.time_period : "",
      (props.actors || []).length ? label("people") + ": " + props.actors.join(", ") : "",
      props.transport ? label("transport") + ": " + label(props.transport) : "", props.feature_type].filter(Boolean);
    return '<div class="geography-feature-context"><p class="ctl-note">' + meta.map(safe).join(" · ") + '</p>' +
      (geometry && geometry.type === "Point" ? '<p class="ctl-note">' + safe(uiFormat("geography_position", {
        longitude: geometry.coordinates[0], latitude: geometry.coordinates[1]
      })) + '</p>' : '') +
      routeFacts(summary) + (props.description ? '<p>' + safe(props.description) + '</p>' : '') +
      (props.waypoint_labels && props.waypoint_labels.length ? '<p>' + props.waypoint_labels.map(safe).join(" → ") + '</p>' : '') + '</div>';
  }
  function html(value, summary) {
    if (!value) return "";
    try { value = validate(value); } catch (_) { return '<p class="ctl-note">' + safe(label("invalid")) + '</p>'; }
    if (!value.features.length) return '<section class="dossier-geography"><h4>' + safe(label("title")) + '</h4><p class="ctl-note">' + safe(label("empty")) + '</p></section>';
    if (!summary || summary.schema_version !== "research-geography-summary-local/1" || !Array.isArray(summary.features) ||
        summary.features.length !== value.features.length || summary.features.some(function(row, index) {
          var feature = value.features[index];
          return !row || row.index !== index || row.label !== feature.properties.label || row.geometry_type !== (feature.geometry ? feature.geometry.type : "unknown");
        })) summary = null;
    var overview = summary ? '<p class="geography-overview">' + safe(uiCountFormat("geography_overview", summary.feature_count, {
      located: number(summary.located_feature_count), unlocated: number(summary.unlocated_feature_count), count: number(summary.feature_count)
    })) + (Number.isFinite(summary.route_length_km) ? '<br><span class="ctl-note">' + safe(uiFormat("geography_route_total", {distance: distance(summary.route_length_km)})) + '</span>' : '') + '</p>' : '';
    var legend = '<div class="geography-legend" aria-label="' + safe(label("legend")) + '">' + types.map(function(type) {
      return '<span><i class="geography-symbol geography-symbol-' + type + '" aria-hidden="true"></i>' + safe(label(type)) + '</span>';
    }).join("") + '</div>';
    var frame = coordinateFrame(value), canMap = Boolean(frame);
    var projectionHint = frame && frame.points.some(function(point) { return Math.abs(point[1]) > 85.0511287798066; }) ?
      '<p class="ctl-note geography-projection-hint">' + safe(label("projection_hint")) + '</p>' : '';
    var mapControls = canMap ? '<button type="button" class="ctl ctl-sm" data-geo-map aria-expanded="false">' + safe(label("map")) + '</button>' +
      '<div class="geography-map-tools" hidden><button type="button" class="ctl ctl-sm" data-geo-fit>' + safe(label("fit")) + '</button>' +
      '<label class="form-checkbox" data-requires-live><input type="checkbox" data-geo-basemap/><span>' + safe(label("basemap")) + '</span></label>' +
      '<p class="ctl-note geography-basemap-hint" data-requires-live>' + safe(label("basemap_hint")) + '</p></div>' +
      '<div class="geography-map" hidden role="group" aria-label="' + safe(label("map_label")) + '"></div><p class="ctl-status geography-map-status" role="status"></p>' : '';
    return '<section class="dossier-geography" data-geo-context="' + safe(mapContext()) + '" data-geo-geometries="' + safe(JSON.stringify(value.features.map(function(feature) { return feature.geometry; }))) + '"><h4>' + safe(label("title")) + '</h4><p class="ctl-note">' + safe(label(window.LixitySite.readOnly ? "snapshot_hint" : "hint")) + '</p>' +
      overview + legend + '<p class="ctl-note geography-navigation-hint">' + safe(label("navigation_hint")) + '</p>' +
      '<div class="geography-selected" role="status" aria-live="polite"><p class="ctl-note">' + safe(label("selected_empty")) + '</p></div>' +
      '<div class="row geography-selection-actions">' + (canMap ? '<button type="button" class="ctl ctl-sm" data-geo-frame disabled>' + safe(label("frame")) + '</button>' : '') +
      '<button type="button" class="ctl ctl-sm" data-geo-details disabled>' + safe(label("details")) + '</button>' +
      '<button type="button" class="ctl ctl-sm" data-geo-clear disabled>' + safe(label("clear")) + '</button></div>' +
      mapControls + projectionHint + '<p class="ctl-note geography-sketch-hint">' + safe(label("sketch_hint")) + '</p>' + sketch(value, true) +
      (summary ? '<details class="geography-method"><summary>' + safe(label("method_title")) + '</summary><p class="ctl-note">' + safe(label("vertex_hint")) + '</p><p class="ctl-note">' + safe(label("method")) + '</p><p class="ctl-note">' +
        safe(uiFormat("geography_radius", {radius: number(summary.earth_radius_km, 4)})) + '</p></details>' : '') +
      '<ol class="geography-feature-list">' + value.features.map(function(feature, index) {
        var props = feature.properties, geometry = feature.geometry;
        return '<li data-geo-feature-index="' + index + '"><button type="button" class="ctl ctl-link geography-feature-select" data-geo-select="' + index + '" aria-pressed="false"><strong>' + safe(props.label) + '</strong></button>' + featureContext(feature, summary && summary.features[index]) +
          (geometry ? '<details><summary>' + safe(label("coordinates")) + '</summary><p class="ctl-note">' + safe(label("coordinate_order")) + '</p><pre>' + safe(coordinateText(geometry)) + '</pre></details>' : '') + '</li>';
      }).join("") + '</ol></section>';
  }
  function showFeatureDetails(entry) {
    entry.querySelector("button[data-geo-select]").focus({preventScroll: true});
    // Arrive at the entry, not only its title at the viewport edge. Reuse the
    // dossier navigation margin so sticky reading controls cannot cover it.
    if (typeof scrollAndFlash === "function") scrollAndFlash(entry, {behavior: "auto"});
    else entry.scrollIntoView({block: "start"});
  }
  function selectFeature(control, keyboardActivation) {
    var root = control.closest(".dossier-geography");
    if (!root) return;
    var index = control.dataset.geoSelect;
    if (!/^(0|[1-9]\d*)$/.test(index || "")) return;
    var entry = root.querySelector('li[data-geo-feature-index="' + index + '"]');
    if (!entry) return;
    // Selection belongs only to this rendered view; repeated history/companion
    // hosts share no state, and replacing the HTML discards the old selection.
    root.querySelectorAll("[data-geo-select]").forEach(function(node) {
      var selected = node.dataset.geoSelect === index;
      node.classList.toggle("is-selected", selected);
      node.setAttribute("aria-pressed", selected ? "true" : "false");
    });
    root.querySelectorAll("li[data-geo-feature-index]").forEach(function(node) {
      node.classList.toggle("is-selected", node === entry);
    });
    var caption = root.querySelector(".geography-selected");
    var heading = document.createElement("strong"); heading.textContent = label("selected_title") + ': ' + entry.querySelector("button[data-geo-select]").textContent;
    var context = entry.querySelector(".geography-feature-context").cloneNode(true);
    context.querySelectorAll("p").forEach(function(paragraph) {
      var characters = Array.from(paragraph.textContent);
      if (characters.length > 280) paragraph.textContent = characters.slice(0, 280).join("") + "…";
    });
    caption.replaceChildren(heading, context);
    var frame = root.querySelector("[data-geo-frame]");
    if (frame) frame.disabled = !JSON.parse(root.dataset.geoGeometries)[Number(index)];
    root.querySelector("[data-geo-details]").disabled = false;
    root.querySelector("[data-geo-clear]").disabled = false;
    var coordinates = entry.querySelector("details");
    if (coordinates) coordinates.open = true;
    // Browser focus can also follow a pointer click. Only explicit keyboard
    // activation moves into the list; pointer selection keeps the map in view.
    if (keyboardActivation) showFeatureDetails(entry);
  }
  function clearSelection(root) {
    root.querySelectorAll(".is-selected").forEach(function(node) { node.classList.remove("is-selected"); });
    root.querySelectorAll("[data-geo-select]").forEach(function(node) { node.setAttribute("aria-pressed", "false"); });
    root.querySelector(".geography-selected").innerHTML = '<p class="ctl-note">' + safe(label("selected_empty")) + '</p>';
    root.querySelectorAll("[data-geo-frame], [data-geo-details], [data-geo-clear]").forEach(function(node) { node.disabled = true; });
  }
  // Choices belong to one rendered reader. A new revision/host starts online;
  // hidden readers keep their choice, while stale project roots never rebind.
  var maps = new Map(), preferences = new WeakMap(), observed = new Set(), pageActive = true;
  function mapContext() {
    return [typeof researchContextToken === "function" ? researchContextToken() : "",
      typeof researchSelectionProjectId === "undefined" ? "" : researchSelectionProjectId].join("\n");
  }
  function visible(root) { return root.isConnected && root.getClientRects().length > 0 && getComputedStyle(root).visibility === "visible"; }
  function viewed(node) {
    if (!pageActive || document.hidden || !visible(node)) return false;
    var bounds = node.getBoundingClientRect();
    if (bounds.bottom <= 0 || bounds.right <= 0 || bounds.top >= innerHeight || bounds.left >= innerWidth) return false;
    // A saved reader may scroll inside its own pane, rather than the window.
    for (var parent = node.parentElement; parent; parent = parent.parentElement) {
      var style = getComputedStyle(parent), clip = parent.getBoundingClientRect();
      if (/(auto|scroll|hidden|clip)/.test(style.overflowY) && (bounds.bottom <= clip.top || bounds.top >= clip.bottom)) return false;
      if (/(auto|scroll|hidden|clip)/.test(style.overflowX) && (bounds.right <= clip.left || bounds.left >= clip.right)) return false;
    }
    return true;
  }
  function preference(root) {
    if (!preferences.has(root)) preferences.set(root, {map: true, tiles: !window.LixitySite.readOnly});
    return preferences.get(root);
  }
  function stopTiles(state, paused) {
    var tiles = state.tiles;
    state.tiles = null;
    if (tiles) state.map.removeLayer(tiles);
    var checkbox = state.root.querySelector("[data-geo-basemap]");
    if (checkbox) checkbox.checked = Boolean(paused && preference(state.root).tiles);
  }
  function stopMap(state) {
    state.map.off("moveend resize", state.repositionNumbers);
    stopTiles(state);
    if (visibilityObserver) visibilityObserver.unobserve(state.host);
    state.map.remove();
    delete state.host._geographyMap;
    state.host.replaceChildren(); state.host.hidden = true;
    state.root.classList.remove("geography-map-active");
    var tools = state.root.querySelector(".geography-map-tools");
    if (tools) tools.hidden = true;
    var toggle = state.root.querySelector("[data-geo-map]");
    if (toggle) { toggle.setAttribute("aria-expanded", "false"); toggle.textContent = label("map"); }
    maps.delete(state.root);
  }
  function fit(state) {
    var bounds = state.layers.getBounds();
    if (bounds.isValid()) state.map.fitBounds(bounds, {padding: [24, 24], maxZoom: 15, animate: false});
  }
  function placeMapNumbers(state) {
    var bounds = state.host.getBoundingClientRect();
    var size = state.map.getSize();
    var positions = [[0, 0], [1, 0], [-1, 0], [0, -1], [0, 1], [1, -1], [-1, -1], [1, 1], [-1, 1],
      [2, 0], [-2, 0], [0, -2], [0, 2]];
    var occupied = state.points.map(function(node) { return node.getBoundingClientRect(); });
    state.host.querySelectorAll(".leaflet-control").forEach(function(control) {
      var box = control.getBoundingClientRect();
      if (box.width && box.height) occupied.push(box);
    });
    state.numbers.forEach(function(tooltip) {
      var node = tooltip.getElement();
      node.style.translate = "";
      node.style.visibility = "";
      delete node.dataset.displaced;
    });
    state.numbers.map(function(tooltip) {
      var node = tooltip.getElement();
      var anchor = state.map.latLngToContainerPoint(tooltip.getLatLng());
      return {node: node, box: node.getBoundingClientRect(), anchor: anchor};
    }).forEach(function(item) {
      var box = item.box, node = item.node, anchor = item.anchor;
      var slot = anchor.x >= 0 && anchor.x <= size.x && anchor.y >= 0 && anchor.y <= size.y &&
        positions.map(function(position) {
          var x = position[0] * (box.width + 4), y = position[1] * (box.height + 4);
          return {x: x, y: y, left: box.left + x, right: box.right + x, top: box.top + y, bottom: box.bottom + y};
        }).find(function(moved) {
          return moved.left >= bounds.left && moved.right <= bounds.right && moved.top >= bounds.top && moved.bottom <= bounds.bottom &&
            !occupied.some(function(other) {
              return moved.left < other.right && moved.right > other.left && moved.top < other.bottom && moved.bottom > other.top;
            });
        });
      // The matching shape and feature list remain selectable when the map is full.
      if (!slot) { node.style.visibility = "hidden"; return; }
      occupied.push(slot);
      if (slot.x || slot.y) {
        node.style.translate = slot.x + "px " + slot.y + "px";
        node.dataset.displaced = "";
      }
    });
  }
  var loadingMaps = new WeakSet();
  function startMap(root) {
    var status = root.querySelector(".geography-map-status"), host = root.querySelector(".geography-map");
    var state;
    if (!window.L && visible(root) && document.getElementById("dossier-map-library") &&
        window.LixityComponents && typeof window.LixityComponents.loadOptionalScript === "function") {
      if (loadingMaps.has(root)) return;
      loadingMaps.add(root);
      window.LixityComponents.loadOptionalScript("dossier-map-library").then(function() {
        loadingMaps.delete(root);
        if (root.isConnected && visible(root) && !maps.has(root) && preference(root).map) startMap(root);
      }, function() {
        loadingMaps.delete(root);
        if (root.isConnected && status) { status.hidden = false; status.textContent = label("map_failed"); }
      });
      return;
    }
    try {
      if (!window.L || !visible(root)) throw invalid();
      var value = validate({type: "FeatureCollection", features: JSON.parse(root.dataset.geoGeometries).map(function(geometry, index) {
        return {type: "Feature", geometry: geometry, properties: {label: root.querySelector('.geography-feature-list button[data-geo-select="' + index + '"]').textContent}};
      })});
      var frame = coordinateFrame(value);
      if (!frame) throw invalid();
      host.hidden = false; root.classList.add("geography-map-active");
      var map = window.L.map(host, {zoomControl: false, scrollWheelZoom: false, minZoom: 0, maxZoom: 19,
        zoomAnimation: false, fadeAnimation: false, markerZoomAnimation: false, inertia: false});
      host._geographyMap = map;
      state = {root: root, host: host, map: map, tiles: null, context: mapContext(), layers: null, numbers: [], points: []};
      state.repositionNumbers = placeMapNumbers.bind(null, state);
      maps.set(root, state);
      if (visibilityObserver) visibilityObserver.observe(host);
      map.setView([frame.points[0][1], frame.longitude(frame.points[0][0])], 5, {animate: false});
      window.L.control.zoom({zoomInTitle: label("zoom_in"), zoomOutTitle: label("zoom_out")}).addTo(map);
      window.L.control.scale({metric: true, imperial: false}).addTo(map);
      state.layers = window.L.geoJSON(value, {
        coordsToLatLng: function(coords) { return window.L.latLng(coords[1], frame.longitude(coords[0])); },
        pointToLayer: function(feature, point) { return window.L.circleMarker(point, {radius: 7}); },
        style: function(feature) { return {color: "var(--accent)", weight: 3, fillOpacity: .12,
          dashArray: feature.geometry.type === "LineString" ? "6 4" : null}; },
      }).addTo(map);
      state.layers.eachLayer(function(layer) {
        var index = value.features.indexOf(layer.feature), node = layer.getElement();
        node.dataset.geoSelect = String(index); node.setAttribute("tabindex", "0");
        node.setAttribute("role", "button"); node.setAttribute("aria-pressed", "false");
        node.setAttribute("aria-label", (index + 1) + ". " + layer.feature.properties.label);
        layer.on("click", function() { selectFeature(node); });
        var title = document.createElementNS("http://www.w3.org/2000/svg", "title"); title.textContent = layer.feature.properties.label;
        node.prepend(title);
        var button = document.createElement("button"); button.type = "button";
        button.textContent = String(index + 1); button.dataset.geoSelect = String(index);
        button.setAttribute("aria-label", node.getAttribute("aria-label")); button.setAttribute("aria-pressed", "false");
        window.L.DomEvent.disableClickPropagation(button);
        button.addEventListener("click", function(event) { event.stopPropagation(); selectFeature(button); });
        var geometry = layer.feature.geometry;
        layer.bindTooltip(button, {permanent: true, interactive: true,
          direction: geometry.type === "Polygon" ? "auto" : "top", className: "geography-map-number"});
        var tooltip = layer.getTooltip(); tooltip.getElement().removeAttribute("role");
        state.numbers.push(tooltip);
        if (geometry.type === "Point") state.points.push(node);
        // Keep route controls clear of nearby point controls. Area labels face
        // inward; spacing follows the actual mouse/touch button footprint.
        if (geometry.type === "LineString") tooltip.options.offset = window.L.point(0, -Math.ceil(button.offsetHeight / 2));
        // Match the sketch's authored anchors, rather than putting route and
        // area numbers at the same computed centre. Map navigation keeps them.
        var anchor = geometry.type === "Point" ? geometry.coordinates : geometry.type === "LineString" ?
          geometry.coordinates[Math.floor(geometry.coordinates.length / 2)] : geometry.coordinates[0][0];
        tooltip.setLatLng(window.L.latLng(anchor[1], frame.longitude(anchor[0])));
      });
      // Areas must not intercept clicks intended for their routes or points.
      state.layers.getLayers().sort(function(a, b) {
        return types.indexOf(b.feature.geometry.type) - types.indexOf(a.feature.geometry.type);
      }).forEach(function(layer) { layer.bringToFront(); });
      var drawing = host.querySelector(".leaflet-overlay-pane > svg");
      if (drawing) { drawing.setAttribute("role", "group"); drawing.setAttribute("aria-label", label("map_label")); }
      fit(state);
      state.repositionNumbers();
      map.on("moveend resize", state.repositionNumbers);
      root.querySelector(".geography-map-tools").hidden = false;
      root.querySelector("[data-geo-basemap]").checked = preference(root).tiles;
      var toggle = root.querySelector("[data-geo-map]");
      toggle.setAttribute("aria-expanded", "true"); toggle.textContent = label("show_sketch");
      if (preference(root).tiles) status.textContent = "";
      var selected = root.querySelector('.geography-feature-list button[data-geo-select][aria-pressed="true"]');
      if (selected) selectFeature(selected);
      startTiles(state);
    } catch (_) {
      preference(root).map = false;
      if (state) stopMap(state);
      else { host.hidden = true; root.classList.remove("geography-map-active"); }
      status.textContent = label("map_failed");
    }
  }
  document.addEventListener("click", function(event) {
    var action = event.target.closest("[data-geo-frame], [data-geo-details], [data-geo-clear]");
    if (action) {
      var owner = action.closest(".dossier-geography"), selected = owner.querySelector('.geography-feature-list button[data-geo-select][aria-pressed="true"]');
      if (action.hasAttribute("data-geo-clear")) { clearSelection(owner); return; }
      if (!selected) return;
      if (action.hasAttribute("data-geo-details")) {
        showFeatureDetails(selected.closest("li[data-geo-feature-index]"));
      } else {
        preference(owner).map = true;
        if (!maps.has(owner)) startMap(owner);
        var selectedState = maps.get(owner);
        if (selectedState) selectedState.layers.eachLayer(function(layer) {
          if (layer.getElement().dataset.geoSelect !== selected.dataset.geoSelect) return;
          var bounds = layer.getBounds ? layer.getBounds() : window.L.latLngBounds([layer.getLatLng()]);
          selectedState.map.fitBounds(bounds, {padding: [24, 24], maxZoom: 15, animate: false});
        });
      }
      return;
    }
    var toggle = event.target.closest("[data-geo-map], [data-geo-fit]");
    if (toggle) {
      var root = toggle.closest(".dossier-geography"), state = maps.get(root);
      if (state && (!state.host.isConnected || state.host !== root.querySelector(".geography-map"))) { stopMap(state); state = null; }
      if (toggle.hasAttribute("data-geo-fit")) { if (state) fit(state); }
      else if (state) { preference(root).map = false; stopMap(state); }
      else { preference(root).map = true; startMap(root); }
      return;
    }
    var control = event.target.closest("[data-geo-select]");
    if (control) selectFeature(control);
  });
  document.addEventListener("keydown", function(event) {
    var control = event.target.closest("svg [data-geo-select]");
    if (!control || !["Enter", " "].includes(event.key)) return;
    event.preventDefault();
    selectFeature(control, true);
  });
  document.addEventListener("change", function(event) {
    if (!event.target.matches("[data-geo-basemap]")) return;
    if (window.LixitySite.readOnly) { event.target.checked = false; return; }
    var root = event.target.closest(".dossier-geography"), state = maps.get(root);
    if (!state || state.context !== mapContext() || !visible(root)) { event.target.checked = false; return; }
    preference(root).tiles = event.target.checked;
    if (!event.target.checked) { stopTiles(state); return; }
    startTiles(state);
  });
  function startTiles(state) {
    if (window.LixitySite.readOnly) return;
    var root = state.root;
    if (state.tiles || !preference(root).tiles || state.context !== mapContext() ||
        root.dataset.geoContext !== mapContext() || !viewed(state.host)) return;
    root.querySelector(".geography-map-status").textContent = "";
    var tiles = window.L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19, keepBuffer: 0, updateWhenIdle: true, referrerPolicy: "origin",
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors',
    });
    state.tiles = tiles;
    root.querySelector("[data-geo-basemap]").checked = true;
    tiles.on("tileerror", function() {
      if (state.tiles !== tiles) return;
      preference(root).tiles = false;
      stopTiles(state); root.querySelector(".geography-map-status").textContent = label("basemap_failed");
    });
    tiles.addTo(state.map);
  }
  document.addEventListener("click", function(event) {
    // Stop requests before a navigation handler can resize a hidden map.
    if (event.target.closest("[data-view], [data-switch-view], [data-rtab]")) maps.forEach(function(state) { stopTiles(state, true); });
  }, true);
  var checkingMaps = false;
  var mapHosts = document.getElementsByClassName("geography-map");
  var observedContainers = new WeakSet();
  var observerConfig = {subtree: true, childList: true, attributes: true,
    attributeFilter: ["class", "style", "hidden", "open", "data-research-token"]};
  var mapMutationObserver = new MutationObserver(scheduleMaps);
  function observeHostContainer(node) {
    if (!node || observedContainers.has(node)) return;
    observedContainers.add(node);
    mapMutationObserver.observe(node, observerConfig);
  }
  ["research-manager", "publication-entries", "modal-research-revision", "workspace-reader"].forEach(function(id) {
    observeHostContainer(document.getElementById(id));
  });
  function refreshMaps() {
    checkingMaps = false;
    maps.forEach(function(state) {
      if (!visible(state.root) || !state.host.isConnected || state.host !== state.root.querySelector(".geography-map") ||
          state.context !== mapContext()) stopMap(state);
      else if (!viewed(state.host)) stopTiles(state, true);
    });
    observed.forEach(function(root) {
      if (!root.isConnected) { if (visibilityObserver) visibilityObserver.unobserve(root); observed.delete(root); }
    });
    if (!mapHosts.length) return;
    document.querySelectorAll(".dossier-geography[data-geo-geometries]").forEach(function(root) {
      if (!root.closest("#research-manager, #publication-entries, #modal-research-revision, #workspace-reader")) {
        observeHostContainer(root);
      }
      if (!root.querySelector("[data-geo-map]")) return;
      if (!observed.has(root)) { observed.add(root); if (visibilityObserver) visibilityObserver.observe(root); }
      if (root.dataset.geoContext !== mapContext() || !preference(root).map || !viewed(root)) return;
      if (!maps.has(root)) startMap(root);
      var state = maps.get(root);
      if (state) startTiles(state);
    });
  }
  function scheduleMaps() {
    // The live collection includes maps inserted outside watched containers.
    // Keep one cleanup pass available when the last tracked map is removed.
    if (checkingMaps || (!mapHosts.length && !observed.size && !maps.size)) return;
    checkingMaps = true;
    var raf = typeof window.requestAnimationFrame === "function" ? window.requestAnimationFrame : function(cb) { return setTimeout(cb, 16); };
    raf(refreshMaps);
  }
  var visibilityObserver = window.IntersectionObserver ? new IntersectionObserver(scheduleMaps) : null;
  document.addEventListener("toggle", scheduleMaps, true);
  document.addEventListener("lixity:viewchange", scheduleMaps);
  document.addEventListener("lixity:workbench-change", scheduleMaps);
  document.addEventListener("scroll", scheduleMaps, {capture: true, passive: true});
  window.addEventListener("resize", scheduleMaps);
  document.addEventListener("visibilitychange", function() {
    if (document.hidden) maps.forEach(function(state) { stopTiles(state, true); });
    else scheduleMaps();
  });
  scheduleMaps();
  window.addEventListener("pagehide", function() { pageActive = false; maps.forEach(stopMap); });
  window.addEventListener("pageshow", function() { pageActive = true; scheduleMaps(); });
  function mount(host, identifier, value) {
    var root = document.createElement("details"); root.id = identifier + "-editor"; root.className = "geography-editor research-details";
    var summary = document.createElement("summary"); summary.textContent = label("title"); root.appendChild(summary);
    var hint = document.createElement("p"); hint.className = "ctl-note"; hint.textContent = label("edit_hint"); root.appendChild(hint);
    var routeHelp = document.createElement("p"); routeHelp.className = "ctl-note geography-route-help"; routeHelp.textContent = label("route_help"); root.appendChild(routeHelp);
    var input = document.createElement("input"); input.type = "hidden"; input.id = identifier; root.appendChild(input);
    var list = document.createElement("div"); list.className = "geography-editor-features"; root.appendChild(list);
    var actions = document.createElement("div"); actions.className = "row";
    var add = document.createElement("button"); add.type = "button"; add.className = "ctl ctl-sm"; add.dataset.geoAdd = ""; add.textContent = label("add"); actions.appendChild(add);
    var download = document.createElement("button"); download.type = "button"; download.className = "ctl ctl-sm";
    download.dataset.geoDownload = ""; download.textContent = label("download"); actions.appendChild(download);
    download.addEventListener("click", function() {
      if (input.disabled) return;
      var geography;
      try { geography = read(); } catch (_) { return; }
      if (!geography) return;
      window.LixityComponents.downloadBlob(
        new Blob([JSON.stringify(geography, null, 2) + "\n"], {type: "application/geo+json"}),
        "dossier-geography.geojson"
      );
    });
    var importLabel = document.createElement("label"); importLabel.className = "form-label"; importLabel.htmlFor = identifier + "-import"; importLabel.textContent = label("import");
    var file = document.createElement("input"); file.type = "file"; file.id = importLabel.htmlFor; file.className = "ctl"; file.accept = ".geojson,.json,application/geo+json,application/json"; file.dataset.geoImport = "";
    root.append(actions, importLabel, file);
    var status = document.createElement("p"); status.className = "ctl-status"; status.setAttribute("role", "status"); status.dataset.geoStatus = ""; root.appendChild(status);
    var preview = document.createElement("div"); preview.className = "geography-editor-preview"; root.appendChild(preview);
    host.appendChild(root);
    var sequence = 0, generation = 0, importing = false;
    function field(card, name) { return card.querySelector('[data-geo-field="' + name + '"]'); }
    function drafts() {
      return Array.from(list.children).map(function(card) {
        var raw = {};
        card.querySelectorAll("[data-geo-field]").forEach(function(control) { raw[control.dataset.geoField] = control.value; });
        return raw;
      });
    }
    function read(quiet) {
      if (importing) {
        if (!quiet) status.textContent = label("import_pending");
        throw new Error(label("import_pending"));
      }
      try {
        var features = drafts().map(function(raw, index) {
          var geometry = null;
          if (raw.type !== "unknown") {
            var rings = raw.coordinates.trim().split(/\n\s*\n/).map(function(ring) {
              return ring.split(/\r?\n/).map(function(line) {
                var text = line.trim();
                function validPair(pair) {
                  return pair.length === 2 && pair.every(function(item) {
                    return /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(item);
                  });
                }
                // Decimal commas are unambiguous when a space separates the coordinates.
                var localized = text.split(/\s+/).map(function(item) { return item.replace(/(\d),(?=\d)/, "$1."); });
                if (validPair(localized)) return localized.map(Number);
                var canonical = text.split(/\s*,\s*|\s+/);
                if (!validPair(canonical)) throw invalid();
                return canonical.map(Number);
              });
            });
            if (raw.type === "Point" && (rings.length !== 1 || rings[0].length !== 1)) throw invalid();
            if (raw.type === "LineString" && rings.length !== 1) throw invalid();
            geometry = {type: raw.type, coordinates: raw.type === "Point" ? rings[0][0] : raw.type === "LineString" ? rings[0] : rings};
          }
          var card = list.children[index], original = card._originalLists;
          function names(key) {
            // Newlines are valid inside imported labels. Keep the exact saved
            // array until its displayed list is edited by the author.
            return raw[key] === card._originalDisplays[key] ? original[key].slice() : raw[key] ? raw[key].split(/\r?\n/) : [];
          }
          function text(key) {
            return Object.prototype.hasOwnProperty.call(card._originalProperties, key) && raw[key] === card._originalDisplays[key] ?
              card._originalProperties[key] : raw[key];
          }
          var props = {label: text("label"), actors: names("actors")};
          ["description", "time_period", "transport", "feature_type"].forEach(function(key) { var value = text(key); if (value !== "") props[key] = value; });
          var waypoints = names("waypoint_labels");
          if (waypoints.length) props.waypoint_labels = waypoints;
          return {type: "Feature", geometry: geometry, properties: props};
        });
        var result = validate(features.length ? {type: "FeatureCollection", features: features} : null);
        status.textContent = "";
        return result;
      } catch (error) { if (!quiet) status.textContent = label("invalid"); throw error; }
    }
    function sync(notify) {
      generation++; importing = false;
      input.value = JSON.stringify(drafts());
      add.disabled = list.children.length >= maxFeatures || input.disabled;
      download.disabled = !list.children.length || input.disabled;
      try { preview.innerHTML = sketch(read(true) || {features: []}); } catch (_) { preview.replaceChildren(); }
      if (notify) input.dispatchEvent(new Event("input", {bubbles: true}));
    }
    function appendFeature(feature) {
      var props = feature.properties || {}, card = document.createElement("fieldset"); card.className = "geography-editor-feature"; card.dataset.geoFeature = "";
      card._originalLists = {actors: (props.actors || []).slice(), waypoint_labels: (props.waypoint_labels || []).slice()};
      card._originalProperties = clone(props);
      var legend = document.createElement("legend"); legend.textContent = label("feature"); card.appendChild(legend);
      var index = ++sequence;
      function control(name, text, type, content, choices) {
        var group = document.createElement("div"); group.className = "form-group";
        var labelNode = document.createElement("label"); labelNode.className = "form-label"; labelNode.htmlFor = identifier + "-" + index + "-" + name; labelNode.textContent = text;
        var node = document.createElement(type === "select" ? "select" : type === "textarea" ? "textarea" : "input");
        node.className = "ctl"; node.id = labelNode.htmlFor; node.dataset.geoField = name;
        if (type === "select") choices.forEach(function(choice) { node.add(new Option(choice[1], choice[0])); });
        else if (type === "textarea") node.rows = name === "coordinates" ? 4 : 2;
        else node.type = "text";
        node.value = content || ""; group.append(labelNode, node); return group;
      }
      card.appendChild(control("label", label("name"), "text", props.label));
      card.appendChild(control("type", label("type"), "select", feature.geometry ? feature.geometry.type : "unknown", types.map(function(type) { return [type, label(type)]; })));
      var coordinates = control("coordinates", label("coordinates"), "textarea", coordinateText(feature.geometry));
      var note = document.createElement("p"); note.className = "ctl-note"; note.textContent = label("coordinate_hint"); coordinates.appendChild(note); card.appendChild(coordinates);
      var options = document.createElement("details"); options.className = "research-details"; var title = document.createElement("summary"); title.textContent = uiLabel("optional_details"); options.appendChild(title);
      options.appendChild(control("actors", label("actors"), "textarea", (props.actors || []).join("\n")));
      options.appendChild(control("transport", label("transport"), "select", props.transport, [["", "—"]].concat(transports.map(function(mode) { return [mode, label(mode)]; }))));
      options.appendChild(control("time_period", uiLabel("research_claim_time"), "text", props.time_period));
      options.appendChild(control("description", label("description"), "textarea", props.description));
      options.appendChild(control("feature_type", label("feature_type"), "text", props.feature_type));
      options.appendChild(control("waypoint_labels", label("waypoints"), "textarea", (props.waypoint_labels || []).join("\n")));
      card.appendChild(options);
      card._originalDisplays = {};
      card.querySelectorAll("[data-geo-field]").forEach(function(control) { card._originalDisplays[control.dataset.geoField] = control.value; });
      var remove = document.createElement("button"); remove.type = "button"; remove.className = "ctl ctl-sm"; remove.dataset.geoRemove = ""; remove.textContent = uiLabel("remove_recent_project"); card.appendChild(remove);
      function updateType() { coordinates.hidden = field(card, "type").value === "unknown"; }
      field(card, "type").addEventListener("change", updateType); updateType(); list.appendChild(card);
      return card;
    }
    function set(next, notify) {
      list.replaceChildren();
      (next && next.features || []).forEach(appendFeature);
      file.value = ""; sync(notify);
    }
    add.addEventListener("click", function() {
      if (input.disabled || list.children.length >= maxFeatures) return;
      var card = appendFeature({geometry: {type: "Point", coordinates: []}, properties: {label: ""}});
      sync(true); field(card, "label").focus();
    });
    list.addEventListener("input", function() { sync(true); });
    list.addEventListener("change", function() { sync(true); });
    list.addEventListener("click", function(event) {
      var remove = event.target.closest("[data-geo-remove]");
      if (!remove || input.disabled) return;
      remove.closest("[data-geo-feature]").remove(); sync(true); add.focus();
    });
    if (!window.LixitySite.readOnly) {
      var search = document.createElement("details"); search.className = "research-details";
      var searchHeading = document.createElement("summary"); searchHeading.textContent = label("place_search");
      var controls = document.createElement("div"); controls.className = "row";
      var query = document.createElement("input"); query.type = "search"; query.className = "ctl"; query.maxLength = 160;
      query.setAttribute("aria-label", label("place_search"));
      var submit = document.createElement("button"); submit.type = "button"; submit.className = "ctl ctl-sm";
      submit.textContent = uiLabel("research_search_action");
      controls.append(query, submit);
      var attribution = document.createElement("p"); attribution.className = "ctl-note";
      attribution.textContent = label("place_search_note");
      var feedback = document.createElement("p"); feedback.className = "ctl-status"; feedback.setAttribute("role", "status");
      var matches = document.createElement("ul");
      search.append(searchHeading, controls, attribution, feedback, matches);
      root.insertBefore(search, list);
      var searchGeneration = 0;
      function clearSearch() {
        searchGeneration++; submit.disabled = false;
        feedback.textContent = ""; matches.replaceChildren();
      }
      query.addEventListener("input", clearSearch);
      submit.addEventListener("click", async function() {
        if (input.disabled || query.value.trim().length < 2) return;
        var serial = ++searchGeneration, draftGeneration = generation;
        var token = researchContextToken();
        submit.disabled = true; matches.replaceChildren(); feedback.textContent = label("place_search_pending");
        function current() {
          return root.isConnected && !input.disabled && serial === searchGeneration &&
            draftGeneration === generation && token === researchContextToken();
        }
        try {
          var result = await window.LixityComponents.postJson(API + "/research-place-search",
            {research_token: token, query: query.value.trim()});
          if (!current()) return;
          if (!result.ok) throw new Error();
          feedback.textContent = result.results.length ? result.snapshot : label("place_search_empty");
          result.results.forEach(function(match) {
            var feature = match.feature, item = document.createElement("li"), choose = document.createElement("button");
            choose.type = "button"; choose.className = "ctl ctl-sm"; choose.textContent = feature.properties.label;
            var detail = document.createElement("p"); detail.className = "ctl-note";
            detail.textContent = match.context.concat(coordinateText(feature.geometry)).join(" · ");
            item.append(choose, detail); matches.appendChild(item);
            choose.addEventListener("click", function() {
              if (!current() || list.children.length >= maxFeatures) return;
              var card = appendFeature(feature);
              sync(true); clearSearch(); field(card, "label").focus();
            });
          });
        } catch (_) {
          if (current()) feedback.textContent = label("place_search_unavailable");
        } finally {
          if (serial === searchGeneration) submit.disabled = false;
        }
      });
      query.addEventListener("keydown", function(event) {
        if (event.key === "Enter") { event.preventDefault(); submit.click(); }
      });
      input.addEventListener("input", clearSearch);
      search.addEventListener("toggle", function() { if (!search.open) clearSearch(); });
    }
    file.addEventListener("change", async function() {
      var selected = file.files[0], request = ++generation, before = input.value;
      if (!selected || input.disabled) return;
      importing = true;
      // Register the new draft immediately: a save response must not clear a
      // file selection whose asynchronous read has not completed yet.
      input.value = JSON.stringify({draft: drafts(), importing: request});
      input.dispatchEvent(new Event("input", {bubbles: true}));
      before = input.value;
      try {
        if (selected.size > maxImportBytes) throw invalid();
        var imported = importGeography(JSON.parse(await selected.text()));
        if (!imported) throw invalid();
        if (!root.isConnected || request !== generation || before !== input.value || input.disabled) return;
        importing = false;
        set(imported, true);
      } catch (_) {
        if (request === generation && root.isConnected) { importing = false; status.textContent = label("import_failed"); }
      }
    });
    input._geographyEditor = {read: read, set: function(next) { set(next, false); }, reset: function() { set(null, false); }};
    set(value || null, false);
    return input;
  }
  window.LixityDossierGeography = {mount: mount, html: html};
  var create = document.getElementById("r-dos-geography-host");
  if (create) mount(create, "r-dos-geography", null);
})();

// Explicit reading progress belongs to this exported publication, not its author project.
(function () {
  "use strict";
  var root = document.getElementById("reader-publication");
  if (!root) return;
  var chapterChoice = root.querySelector("#publication-reader-chapter");
  if (chapterChoice) chapterChoice.addEventListener("change", function() {
    if (!chapterChoice.value) return;
    var target = document.getElementById(chapterChoice.value);
    if (target && root.contains(target)) scrollAndFlash(target);
  });
  var publication = window.LixitySite.publication;
  if (!publication || !["lixity-reader-publication/1", "lixity-reader-publication/2"].includes(publication.schema_version) || !Array.isArray(publication.entries)) return;
  var cap = publication.max_chapter;
  if (!Number.isInteger(cap) || cap < 0) return;
  var progress = root.querySelector("#publication-progress");
  var previewProgress = root.querySelector("#publication-preview-progress");
  var previewForm = root.querySelector("#publication-preview-form");
  var previewOpen = root.querySelector("#publication-preview-open");
  var status = root.querySelector("#publication-progress-status");
  var entries = root.querySelector("#publication-entries");
  var contents = root.querySelector("#publication-contents");
  var search = root.querySelector("#publication-context-search");
  var storageKey = "lixity_publication_progress:" + publication.profile + ":" + publication.identity + ":" + publication.source_sha256 + ":" + cap;
  var saved = 0, preview = null, storageFailed = false;
  try {
    var stored = JSON.parse(localStorage.getItem(storageKey));
    if (typeof stored === "number" && Number.isInteger(stored) && stored >= 0 && stored <= cap) saved = stored;
  } catch (_) { /* Missing, corrupt and unavailable storage start before chapter one. */ }
  progress.value = String(saved);
  function selected(control) {
    var value = Number(control.value);
    return Number.isInteger(value) && value >= 0 && value <= cap &&
      Array.from(control.options).some(function(option) { return !option.disabled && option.value === control.value; }) ? value : null;
  }
  function chapter(value) {
    return value === 0 ? uiLabel("publication_before") : uiFormat("publication_chapter", {number:value});
  }
  function announce() {
    status.textContent = (preview === null ? uiFormat("publication_status", {chapter:chapter(saved)}) :
      uiFormat("publication_preview_status", {chapter:chapter(preview)})) +
      (storageFailed ? " " + uiLabel("publication_storage") : "");
  }
  function sourceLink(citation) {
    if (!citation.source_id || !citation.source_version_id) return "";
    var href = window.LixitySite.resourceUrl(window.LixitySite.snapshotEndpoint("site-resource", {
      source_id:citation.source_id, version_id:citation.source_version_id}));
    return href ? '<p><a href="' + escapeHtml(href) + '" download>' + escapeHtml(uiLabel("site_source_original")) + '</a></p>' : '';
  }
  function render() {
    // Detaching a revealed card must never leave keyboard focus on the body.
    if (entries.contains(document.activeElement)) progress.focus({preventScroll:true});
    var through = preview === null ? saved : preview;
    var query = search.value.trim().toLocaleLowerCase();
    var available = publication.entries.filter(function(entry) {
      return entry.reveal_after_chapter <= through && (!query ||
        (entry.title + "\n" + entry.body).toLocaleLowerCase().includes(query));
    });
    contents.replaceChildren(); entries.replaceChildren();
    var list = document.createElement("ul");
    available.forEach(function(entry) {
      var id = "publication-" + entry.id;
      var link = document.createElement("a"), item = document.createElement("li");
      link.href = "#" + id; link.textContent = entry.title;
      item.appendChild(link); list.appendChild(item);
      var article = document.createElement("article"), heading = document.createElement("h3");
      article.id = id; heading.textContent = entry.title; heading.tabIndex = -1;
      var body = document.createElement("div"); body.className = "research-prose markdown-body";
      var context = {project_id:publication.project_id, local_images:entry.local_images, images:entry.images || [], media:entry.media || []};
      body.innerHTML = renderSafeMarkdown(entry.body, context) +
        (entry.citations || []).map(function(citation) { return researchCitationHtml(citation, false) + sourceLink(citation); }).join("") +
        (entry.geography && window.LixityDossierGeography ? window.LixityDossierGeography.html(entry.geography) : "");
      var origin = document.createElement("p"); origin.className = "ctl-note";
      origin.textContent = researchDossierOriginLabel(entry.origin);
      article.append(heading, origin, body); entries.appendChild(article);
      link.addEventListener("click", function(event) {
        event.preventDefault(); heading.focus({preventScroll:true}); scrollAndFlash(article);
      });
    });
    if (available.length) contents.appendChild(list);
    else {
      var empty = document.createElement("p"); empty.className = "ctl-note";
      empty.textContent = query ? uiFormat("research_no_hits", {query:search.value.trim()}) : uiLabel("publication_empty"); entries.appendChild(empty);
    }
    root.querySelector("#publication-context-count").textContent = uiCountFormat("publication_available", available.length);
    announce();
  }
  function save(value) {
    saved = value; preview = null; progress.value = String(saved);
    previewForm.hidden = true; previewOpen.setAttribute("aria-expanded", "false");
    try { localStorage.setItem(storageKey, JSON.stringify(saved)); storageFailed = false; }
    catch (_) { storageFailed = true; }
    render();
  }
  root.querySelector("#publication-progress-form").addEventListener("submit", function(event) {
    event.preventDefault(); var value = selected(progress); if (value !== null) save(value);
  });
  root.querySelector("#publication-progress-reset").addEventListener("click", function() { save(0); });
  previewOpen.addEventListener("click", function() {
    previewForm.hidden = false; previewOpen.setAttribute("aria-expanded", "true");
    previewProgress.value = String(saved); previewProgress.focus();
  });
  previewForm.addEventListener("submit", function(event) {
    event.preventDefault(); var value = selected(previewProgress);
    if (value !== null) { preview = value; render(); }
  });
  root.querySelector("#publication-preview-close").addEventListener("click", function() {
    preview = null; previewForm.hidden = true; previewOpen.setAttribute("aria-expanded", "false");
    previewOpen.focus(); render();
  });
  search.addEventListener("input", render);
  var introduction = root.querySelector(".publication-introduction");
  if (introduction) introduction.innerHTML = renderSafeMarkdown(publication.introduction || "");
  render();
})();
