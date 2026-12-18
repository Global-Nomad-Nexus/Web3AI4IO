"""Fixed chain filters shared with the historical collectors."""

CLANKER_FACTORY = "0xe85a59c628f7d27878aceb4bf3b35733630083a9"
CLANKER_CREATED = "0x9299d1d1a88d8e1abdc591ae7a167a6bc63a8f17d695804e9091ee33aa89fb67"

MANAGERS = (
    {
        "version": "v1",
        "address": "0xec4549cadce5da21df6e6422d448034b5233bfbc",
        "deployment_block": 40_138_454,
        "token_create_topic": "0x396d5e902b675b032348d3d2e9517ee8f0c4a926603fbc075d3d282ff00cad20",
        "lifecycle_event": "TradeStop",
        "lifecycle_topic": "0x8f9ab4bd7eff0d085f91575d50cd83f97aa5258e24ded7630d4fd6739e857132",
        "fields": 8,
    },
    {
        "version": "v2",
        "address": "0x5c952063c7fc8610ffdb798152d69f0b9550762b",
        "deployment_block": 41_983_675,
        "token_create_topic": "0x396d5e902b675b032348d3d2e9517ee8f0c4a926603fbc075d3d282ff00cad20",
        "lifecycle_event": "LiquidityAdded",
        "lifecycle_topic": "0xc18aa71171b358b706fe3dd345299685ba21a5316c66ffa9e319268b033c44b0",
        "fields": 8,
    },
)

CONTRACT_HEX = "c22dd1b7bc7574e94563c8282f64b065bc07b2fa"
TOKEN_CREATE_TOPIC = "1ff0a01c8968e3551472812164f233abb579247de887db8cbb18281c149bee7a"
TOKEN_LAUNCHED_TOPIC = "2ab676eef3f76f1bd4e765a352c6cd81e62702f7ad3d363291c8b60582a45250"
NEW_IMPLEMENTATION_TOPIC = "d604de94d45953f9138079ec1b82d533cb2160c906d1076d1f7ed54befbca97a"
