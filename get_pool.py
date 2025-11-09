from sugar.chains import BaseChain
from dotenv import load_dotenv
from typing import List, Optional, Dict, Any
load_dotenv()

def get_pools(
    token0_address: str, 
    token1_address: str, 
    pool_type: str = "all",  # "all", "cl", "non_cl"
    show_details: bool = True
) -> Optional[List[Dict[str, Any]]]:
    """
    获取指定代币对的流动性池信息
    
    Args:
        token0_address: 代币0地址
        token1_address: 代币1地址
        pool_type: 池子类型 ("all": 所有池, "cl": 集中性池, "non_cl": 非集中性池)
        show_details: 是否显示详细信息
        
    Returns:
        池子信息列表或None
    """
    with BaseChain() as chain:
        pools = chain.get_pools()
        if not pools:
            print("无法找到池子，请检查网络或SDK。")
            return None

        token0_address = token0_address.lower()
        token1_address = token1_address.lower()

        # 过滤指定代币对的池子
        filtered_pools = [
            pool for pool in pools
            if (
                (pool.token0.token_address.lower() == token0_address and 
                 pool.token1.token_address.lower() == token1_address) or 
                (pool.token0.token_address.lower() == token1_address and 
                 pool.token1.token_address.lower() == token0_address)
            )
        ]

        if not filtered_pools:
            print("⚠️  未找到指定代币对的流动性池。")
            return None

        # 根据池子类型进一步过滤
        if pool_type == "cl":
            filtered_pools = [pool for pool in filtered_pools if pool.is_cl]
        elif pool_type == "non_cl":
            filtered_pools = [pool for pool in filtered_pools if not pool.is_cl]
        # pool_type == "all" 时不过滤

        if not filtered_pools:
            pool_type_name = "集中性" if pool_type == "cl" else "非集中性"
            print(f"⚠️  未找到指定代币对的{pool_type_name}流动性池。")
            return None

        if show_details:
            print(f"\n✅ 找到 {len(filtered_pools)} 个流动性池:\n")
            for i, pool in enumerate(filtered_pools, 1):
                pool_type_str = "集中性流动性(CL)" if pool.is_cl else "常规流动性"
                print(f"池子 #{i}:")
                print(f"  LP 地址: {pool.lp}")
                print(f"  池子类型: {pool_type_str}")
                print(f"  LP 类型: {pool.type}")
                print(f"  代币0: {pool.token0.symbol} ({pool.token0.token_address})")
                print(f"  代币1: {pool.token1.symbol} ({pool.token1.token_address})")
                print(f"  手续费: {pool.pool_fee}%")
                if hasattr(pool, 'apr') and pool.apr:
                    print(f"  APR: {pool.apr:.2f}%")
                if hasattr(pool, 'tvl') and pool.tvl:
                    print(f"  TVL: ${pool.tvl:,.2f}")
                if hasattr(pool, 'volume_24h') and pool.volume_24h:
                    print(f"  24小时交易量: ${pool.volume_24h:,.2f}")
                print("-" * 60)

        # 返回结构化的池子信息
        result = []
        for pool in filtered_pools:
            pool_info = {
                'lp_address': pool.lp,
                'is_cl': pool.is_cl,
                'pool_type': pool.type,
                'token0': {
                    'symbol': pool.token0.symbol,
                    'address': pool.token0.token_address,
                    'decimals': getattr(pool.token0, 'decimals', 18)
                },
                'token1': {
                    'symbol': pool.token1.symbol,
                    'address': pool.token1.token_address,
                    'decimals': getattr(pool.token1, 'decimals', 18)
                },
                'fee': pool.pool_fee,
                'apr': getattr(pool, 'apr', None),
                'tvl': getattr(pool, 'tvl', None),
                'volume_24h': getattr(pool, 'volume_24h', None)
            }
            result.append(pool_info)

        return result

def get_best_pool(
    token0_address: str, 
    token1_address: str, 
    pool_type: str = "all",
    criteria: str = "tvl"  # "tvl", "volume", "apr"
) -> Optional[Dict[str, Any]]:
    """
    获取最佳流动性池（基于TVL、交易量或APR）
    
    Args:
        token0_address: 代币0地址
        token1_address: 代币1地址
        pool_type: 池子类型 ("all", "cl", "non_cl")
        criteria: 排序标准 ("tvl", "volume", "apr")
        
    Returns:
        最佳池子信息或None
    """
    pools = get_pools(token0_address, token1_address, pool_type, show_details=False)
    
    if not pools:
        return None
    
    # 根据标准排序
    if criteria == "tvl":
        pools.sort(key=lambda x: x.get('tvl', 0) or 0, reverse=True)
    elif criteria == "volume":
        pools.sort(key=lambda x: x.get('volume_24h', 0) or 0, reverse=True)
    elif criteria == "apr":
        pools.sort(key=lambda x: x.get('apr', 0) or 0, reverse=True)
    
    best_pool = pools[0]
    
    print(f"\n🎯 最佳池子推荐 (基于{criteria.upper()}):")
    pool_type_str = "集中性流动性(CL)" if best_pool['is_cl'] else "常规流动性"
    print(f"  LP 地址: {best_pool['lp_address']}")
    print(f"  池子类型: {pool_type_str}")
    print(f"  代币对: {best_pool['token0']['symbol']}/{best_pool['token1']['symbol']}")
    print(f"  手续费: {best_pool['fee']}%")
    if best_pool.get('tvl'):
        print(f"  TVL: ${best_pool['tvl']:,.2f}")
    if best_pool.get('volume_24h'):
        print(f"  24小时交易量: ${best_pool['volume_24h']:,.2f}")
    if best_pool.get('apr'):
        print(f"  APR: {best_pool['apr']:.2f}%")
    
    return best_pool

def compare_pools(
    token0_address: str, 
    token1_address: str
) -> None:
    """
    比较集中性池和非集中性池
    """
    print(f"\n📊 {token0_address[:8]}.../{token1_address[:8]}... 池子对比")
    print("=" * 80)
    
    # 获取所有池子
    all_pools = get_pools(token0_address, token1_address, "all", show_details=False)
    if not all_pools:
        return
    
    cl_pools = [p for p in all_pools if p['is_cl']]
    non_cl_pools = [p for p in all_pools if not p['is_cl']]
    
    print(f"集中性流动性池 (CL): {len(cl_pools)} 个")
    print(f"常规流动性池: {len(non_cl_pools)} 个")
    print(f"总计: {len(all_pools)} 个池子")
    
    # CL池统计
    if cl_pools:
        avg_cl_tvl = sum(p.get('tvl', 0) or 0 for p in cl_pools) / len(cl_pools)
        avg_cl_apr = sum(p.get('apr', 0) or 0 for p in cl_pools) / len(cl_pools)
        print(f"\n📈 集中性池平均数据:")
        print(f"  平均 TVL: ${avg_cl_tvl:,.2f}")
        print(f"  平均 APR: {avg_cl_apr:.2f}%")
    
    # 非CL池统计
    if non_cl_pools:
        avg_non_cl_tvl = sum(p.get('tvl', 0) or 0 for p in non_cl_pools) / len(non_cl_pools)
        avg_non_cl_apr = sum(p.get('apr', 0) or 0 for p in non_cl_pools) / len(non_cl_pools)
        print(f"\n📊 常规池平均数据:")
        print(f"  平均 TVL: ${avg_non_cl_tvl:,.2f}")
        print(f"  平均 APR: {avg_non_cl_apr:.2f}%")

if __name__ == "__main__":
    # 示例代币地址
    WETH = "0x4200000000000000000000000000000000000006"
    USDC = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
    AERO = "0x940181a94A35A4569E4529A3CDfB74e38FD98631"
    
    print("🎯 Aerodrome 流动性池查询工具")
    print("=" * 50)
    
    # 示例1: 获取所有池子
    print("\n1. 获取 WETH/USDC 所有池子:")
    get_pools(WETH, USDC, "all")
    
    # 示例2: 只获取集中性池
    print("\n2. 获取 WETH/USDC 集中性池:")
    get_pools(WETH, USDC, "cl")
    
    # 示例3: 只获取非集中性池
    print("\n3. 获取 WETH/USDC 非集中性池:")
    get_pools(WETH, USDC, "non_cl")
    
    # 示例4: 获取最佳池子
    print("\n4. 获取 WETH/USDC 最佳池子 (基于TVL):")
    get_best_pool(WETH, USDC, "all", "tvl")
    
    # 示例5: 池子对比
    print("\n5. WETH/USDC 池子对比:")
    compare_pools(WETH, USDC)
    
    # 示例6: 另一个代币对
    print("\n6. 获取 AERO/WETH 集中性池:")
    get_pools(AERO, WETH, "cl")