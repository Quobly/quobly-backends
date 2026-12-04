import grpc

from alloy_gateway_client.channel.bearer_token_interceptor import BearerTokenInterceptor


def get_grpc_channel(
    server_address: str,
    authentication_token: str,
) -> grpc.aio.Channel:
    is_secure = not (
        server_address.startswith("localhost:")
        or server_address.startswith("127.0.0.1:")
    )

    credentials = grpc.ssl_channel_credentials() if is_secure else None

    if is_secure:
        return grpc.aio.secure_channel(
            server_address,
            credentials,
            interceptors=[
                BearerTokenInterceptor(authentication_token),
            ],
        )

    return grpc.aio.insecure_channel(
        server_address,
        interceptors=[
            BearerTokenInterceptor(authentication_token),
        ],
    )
