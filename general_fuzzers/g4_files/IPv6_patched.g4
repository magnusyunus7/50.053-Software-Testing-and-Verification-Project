// IPv6.g4 - Full IPv6 address grammar for ANTLR 4
// Supports all valid forms from RFC 4291 and RFC 5952
// Including compressed ::, IPv4-mapped, and IPv4-compatible addresses

grammar IPv6;

ipv6Address
    : fullIpv6
    | compressedIpv6
    | ipv4MappedIpv6
    | ipv4CompatibleIpv6
    ;

fullIpv6
    : h16 (':' h16){7}
    ;

compressedIpv6
    : (h16 ':')? (h16 ':')? (h16 ':')? (h16 ':')? (h16 ':')? (h16 ':')? '::' (h16 (':' h16)*)?
    | (h16 ':'){1,7} '::'
    | '::' (h16 (':' h16)*)?
    ;

ipv4MappedIpv6
    : '::ffff:' ipv4Address
    | (h16 ':'){5} 'ffff:' ipv4Address
    | (h16 ':'){6} ipv4Address   // IPv4-compatible (deprecated but still parsed)
    ;

ipv4CompatibleIpv6
    : '::' ipv4Address
    ;

// Helper rules
h16
    : HEXDIGIT HEXDIGIT? HEXDIGIT? HEXDIGIT?
    ;

ipv4Address
    : decOctet '.' decOctet '.' decOctet '.' decOctet
    ;

decOctet
    : '25' ('0'|'1'|'2'|'3'|'4'|'5')
    | '2' ('0'|'1'|'2'|'3'|'4') DIGIT
    | '1' DIGIT DIGIT
    | ('1'|'2'|'3'|'4'|'5'|'6'|'7'|'8'|'9')? DIGIT
    ;

// Lexer rules
HEXDIGIT : ('0'|'1'|'2'|'3'|'4'|'5'|'6'|'7'|'8'|'9'|'a'|'b'|'c'|'d'|'e'|'f'|'A'|'B'|'C'|'D'|'E'|'F') ;
DIGIT    : ('0'|'1'|'2'|'3'|'4'|'5'|'6'|'7'|'8'|'9') ;

// Optional whitespace (usually IPv6 addresses have none, but harmless)
WS       : [ \t\r\n]+ -> skip ;
