# Agent-Aerodrome 性流动池操作样例

## 先决条件：
1. 安装sugar-sdk: 
          pip install git+https://github.com/velodrome-finance/sugar-sdk.git@v0.3.1

2. 修改sugar-sdk 配置参数 pools_count_upper_bound = 20000（默认参数无法检索到CL-POOL）
   
   


## 主要功能:

- get_pool：基于sugar-sdk的get_pool编辑的流动性池过滤工具
    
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


- lp_v2: V2池的流动性操作样例
  
          """使用示例"""
          print("🎯 Aerodrome V2流动性管理示例")
          print("=" * 50)
          
          # 初始化
          liquidity = AerodromeV2Liquidity(network="mainnet")
          
          # 检查余额
          print("\n💰 代币余额:")
          for token in ['USDC', 'DAI', 'ETH']:
          try:
                    balance = liquidity.get_token_balance(token)
                    print(f"   {token}: {balance:.6f}")
          except:
                    print(f"   {token}: 0")
          
          # 检查 LP 余额
          print("\n🏊 LP Token 余额:")
          lp_balance = liquidity.get_lp_balance("USDC", "DAI", stable=True)
          print(f"   USDC/DAI: {lp_balance:.6f}")
          
          # 示例1: 添加流动性 (注释状态)
          print("\n1. 添加流动性示例:")
          # result = liquidity.add_liquidity(
          #     token_a="USDC",
          #     token_b="DAI",
          #     amount_a=10.0,
          #     amount_b=10.0,
          #     stable=True,
          #     slippage=0.5
          # )
          
          # 示例2: 移除流动性 (注释状态)
          print("\n2. 移除流动性示例:")
          # result = liquidity.remove_liquidity(
          #     token_a="USDC",
          #     token_b="DAI", 
          #     stable=True,
          #     lp_token_amount=1.0,  # 移除1个LP Token
          #     slippage=1.0
          # )




- lp_v2: V3池的流动性操作样例