grammar IPv6;

ip
    : full
    | compressed
    ;

full
    : h16 ':' h16 ':' h16 ':' h16 ':' h16 ':' h16 ':' h16 ':' h16 EOF
    ;

compressed
    : (h16 ':')* '::' (h16 ':')* h16? EOF
    ;

h16
    : HEXDIG HEXDIG? HEXDIG? HEXDIG?
    ;

HEXDIG: [0-9a-fA-F];

WS: [ \t\r\n]+ -> skip;