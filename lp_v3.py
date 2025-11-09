import os
import math
from web3 import Web3
from typing import Dict, Optional, Tuple, List
from decimal import Decimal
from dotenv import load_dotenv

# 导入 ABI
from abis import ERC20_ABI, NFPM_ABI_ABI

load_dotenv()

class ConcentratedLiquidity:
    """
    Aerodrome 集中性流动性管理
    基于 NonfungiblePositionManager 合约的正确实现
    """
    
    def __init__(self, network: str = "mainnet", private_key: str = None):
        self.network = network
        
        # 网络配置
        self.RPC_URLS = {
            'mainnet': 'https://lb.drpc.org/base/Ais_qY1vsEmZjQcXcYVk_Pejdy7njvQR8IwwzltYSRe_'
        }
        
        # 合约地址
        self.CONTRACTS = {
            'mainnet': {
                'NFPM_ABI': Web3.to_checksum_address('0x827922686190790b37229fd06084350e74485b72'),
            }
        }
        
        # 初始化 Web3
        self.w3 = Web3(Web3.HTTPProvider(self.RPC_URLS[network]))
        if not self.w3.is_connected():
            raise Exception(f"无法连接到 {network} 网络")
        
        # 设置账户
        self.private_key = private_key or os.getenv('SUGAR_PK')
        if not self.private_key:
            self.private_key = private_key or os.getenv('SUGAR_PK')
            raise Exception("请提供私钥或设置 SUGAR_PK 环境变量")

        self.account = self.w3.eth.account.from_key(self.private_key)
        
        # 初始化合约
        self.position_manager = self.w3.eth.contract(
            address=self.CONTRACTS[network]['NFPM_ABI'],
            abi=NFPM_ABI_ABI
        )
        
        print(f"✅ 集中性流动性管理器初始化成功")
        print(f"   网络: {network}")
        print(f"   地址: {self.account.address}")
    
    def create_and_initialize_pool_if_necessary(
        self,
        token0: str,
        token1: str,
        tickSpacing: int,
        sqrtPriceX96: int
    ) -> str:
        """
        如果需要的话创建并初始化池子
        
        Returns:
            池子地址
        """
        try:
            # 获取池子地址
            pool_address = self.position_manager.functions.getPool(
                Web3.to_checksum_address(token0),
                Web3.to_checksum_address(token1),
                tickSpacing
            ).call()
            
            if pool_address == '0x0000000000000000000000000000000000000000':
                print(f"   池子不存在，正在创建...")
                # 创建池子
                transaction = self.position_manager.functions.createAndInitializePoolIfNecessary(
                    token0,
                    token1,
                    tickSpacing,
                    sqrtPriceX96
                ).build_transaction(self._get_tx_params())
                
                result = self._send_transaction(transaction)
                if result['success']:
                    # 再次获取池子地址
                    pool_address = self.position_manager.functions.getPool(
                        Web3.to_checksum_address(token0),
                        Web3.to_checksum_address(token1),
                        tickSpacing
                    ).call()
                    print(f"   池子创建成功: {pool_address}")
                else:
                    raise Exception("池子创建失败")
            else:
                print(f"   使用现有池子: {pool_address}")
            
            return pool_address
            
        except Exception as e:
            print(f"池子处理失败: {e}")
            raise
    
    def mint(
        self,
        token0: str,
        token1: str,
        tickSpacing: int,
        tick_lower: int,
        tick_upper: int,
        amount0_desired: int,
        amount1_desired: int,
        amount0_min: int = 0,
        amount1_min: int = 0,
        recipient: str = None,
        deadline: int = None,
        sqrtPriceX96: int = None
    ) -> Dict:
        """
        创建新的集中性流动性位置
        
        Args:
            token0: 代币0地址
            token1: 代币1地址
            tickSpacing: tick间隔
            tick_lower: 价格区间下限
            tick_upper: 价格区间上限
            amount0_desired: 代币0期望数量 (最小单位)
            amount1_desired: 代币1期望数量 (最小单位)
            amount0_min: 代币0最小接受数量 (最小单位)
            amount1_min: 代币1最小接受数量 (最小单位)
            recipient: NFT接收地址
            deadline: 交易截止时间
            sqrtPriceX96: 初始价格 (如果池子不存在)
            
        Returns:
            交易结果
        """
        try:
            print(f"\n🚀 创建集中性流动性位置")
            print(f"   代币对: {self._get_token_symbol(token0)}/{self._get_token_symbol(token1)}")
            print(f"   Tick间隔: {tickSpacing}")
            print(f"   价格区间: [{tick_lower}, {tick_upper}]")
            print(f"   期望数量: {amount0_desired} + {amount1_desired}")
            
            # 确保 token0 < token1
            if token0.lower() > token1.lower():
                token0, token1 = token1, token0
                amount0_desired, amount1_desired = amount1_desired, amount0_desired
                amount0_min, amount1_min = amount1_min, amount0_min
                print(f"   已交换代币顺序")
            
            # 设置参数
            to_address = recipient or self.account.address
            if deadline is None:
                deadline = self.w3.eth.get_block('latest')['timestamp'] + 1200
            
            # 检查余额并授权
            token0_info = self._get_token_info(token0)
            token1_info = self._get_token_info(token1)
            
            self._check_balance_and_approve(token0, token0_info, amount0_desired, self.position_manager.address)
            self._check_balance_and_approve(token1, token1_info, amount1_desired, self.position_manager.address)
            
            # 如果有 sqrtPriceX96，确保池子存在
            if sqrtPriceX96 is not None:
                pool_address = self.create_and_initialize_pool_if_necessary(
                    token0, token1, tickSpacing, sqrtPriceX96
                )
            
            # 构建 MintParams
            # 根据 Aerodrome 的 NonfungiblePositionManager，参数结构应该是：
            params = {
                'token0': Web3.to_checksum_address(token0),
                'token1': Web3.to_checksum_address(token1),
                'tickSpacing': tickSpacing,
                'tickLower': tick_lower,
                'tickUpper': tick_upper,
                'amount0Desired': amount0_desired,
                'amount1Desired': amount1_desired,
                'amount0Min': amount0_min,
                'amount1Min': amount1_min,
                'recipient': to_address,
                'deadline': deadline,
                'sqrtPriceX96': 0,  # 占位符
            }
            
            # 调用 mint 函数
            transaction = self.position_manager.functions.mint(params).build_transaction(
                self._get_tx_params()
            )
            
            result = self._send_transaction(transaction)
            
            if result['success']:
                print(f"✅ 流动性位置创建成功!")
                print(f"   交易哈希: {result['tx_hash']}")
                
                # 尝试解析 tokenId
                token_id = self._parse_mint_result(result['receipt'])
                if token_id:
                    result['token_id'] = token_id
                    print(f"   NFT Token ID: {token_id}")
            else:
                print(f"❌ 创建失败: {result['error']}")
            
            return result
            
        except Exception as e:
            error_msg = f"创建流动性位置失败: {str(e)}"
            print(f"❌ {error_msg}")
            return {
                'success': False,
                'error': error_msg
            }
    
    def increase_liquidity(
        self,
        token_id: int,
        amount0_desired: int,
        amount1_desired: int,
        amount0_min: int = 0,
        amount1_min: int = 0,
        deadline: int = None
    ) -> Dict:
        """
        增加已有位置的流动性
        
        Args:
            token_id: NFT Token ID
            amount0_desired: 代币0期望数量 (最小单位)
            amount1_desired: 代币1期望数量 (最小单位)
            amount0_min: 代币0最小接受数量 (最小单位)
            amount1_min: 代币1最小接受数量 (最小单位)
            deadline: 交易截止时间
            
        Returns:
            交易结果
        """
        try:
            print(f"\n📈 增加流动性")
            print(f"   Token ID: {token_id}")
            print(f"   增加数量: {amount0_desired} + {amount1_desired}")
            
            # 设置参数
            if deadline is None:
                deadline = self.w3.eth.get_block('latest')['timestamp'] + 1200
            
            # 获取位置信息以授权正确的代币
            position = self.get_position(token_id)
            if position:
                token0 = position['token0']
                token1 = position['token1']
                
                token0_info = self._get_token_info(token0)
                token1_info = self._get_token_info(token1)
                
                self._check_balance_and_approve(token0, token0_info, amount0_desired, self.position_manager.address)
                self._check_balance_and_approve(token1, token1_info, amount1_desired, self.position_manager.address)
            
            # 构建 IncreaseLiquidityParams
            params = {
                'tokenId': token_id,
                'amount0Desired': amount0_desired,
                'amount1Desired': amount1_desired,
                'amount0Min': amount0_min,
                'amount1Min': amount1_min,
                'deadline': deadline
            }
            
            transaction = self.position_manager.functions.increaseLiquidity(params).build_transaction(
                self._get_tx_params()
            )
            
            result = self._send_transaction(transaction)
            
            if result['success']:
                print(f"✅ 流动性增加成功!")
                print(f"   交易哈希: {result['tx_hash']}")
            else:
                print(f"❌ 增加失败: {result['error']}")
            
            return result
            
        except Exception as e:
            error_msg = f"增加流动性失败: {str(e)}"
            print(f"❌ {error_msg}")
            return {
                'success': False,
                'error': error_msg
            }
    
    def decrease_liquidity(
        self,
        token_id: int,
        liquidity: int,
        amount0_min: int = 0,
        amount1_min: int = 0,
        deadline: int = None
    ) -> Dict:
        """
        减少流动性
        
        Args:
            token_id: NFT Token ID
            liquidity: 要减少的流动性数量
            amount0_min: 代币0最小接受数量
            amount1_min: 代币1最小接受数量
            deadline: 交易截止时间
            
        Returns:
            交易结果
        """
        try:
            print(f"\n📉 减少流动性")
            print(f"   Token ID: {token_id}")
            print(f"   减少流动性: {liquidity}")
            
            if deadline is None:
                deadline = self.w3.eth.get_block('latest')['timestamp'] + 1200
            
            params = {
                'tokenId': token_id,
                'liquidity': liquidity,
                'amount0Min': amount0_min,
                'amount1Min': amount1_min,
                'deadline': deadline
            }
            
            transaction = self.position_manager.functions.decreaseLiquidity(params).build_transaction(
                self._get_tx_params()
            )
            
            result = self._send_transaction(transaction)
            
            if result['success']:
                print(f"✅ 流动性减少成功!")
                print(f"   交易哈希: {result['tx_hash']}")
            else:
                print(f"❌ 减少失败: {result['error']}")
            
            return result
            
        except Exception as e:
            error_msg = f"减少流动性失败: {str(e)}"
            print(f"❌ {error_msg}")
            return {
                'success': False,
                'error': error_msg
            }
    
    def collect(
        self,
        token_id: int,
        recipient: str = None,
        amount0_max: int = 2**128-1,
        amount1_max: int = 2**128-1
    ) -> Dict:
        """
        收集费用
        
        Args:
            token_id: NFT Token ID
            recipient: 费用接收地址
            amount0_max: 代币0最大收集数量
            amount1_max: 代币1最大收集数量
            
        Returns:
            交易结果
        """
        try:
            print(f"\n💰 收集费用")
            print(f"   Token ID: {token_id}")
            
            to_address = recipient or self.account.address
            
            params = {
                'tokenId': token_id,
                'recipient': to_address,
                'amount0Max': amount0_max,
                'amount1Max': amount1_max
            }
            
            transaction = self.position_manager.functions.collect(params).build_transaction(
                self._get_tx_params()
            )
            
            result = self._send_transaction(transaction)
            
            if result['success']:
                print(f"✅ 费用收集成功!")
                print(f"   交易哈希: {result['tx_hash']}")
            else:
                print(f"❌ 收集失败: {result['error']}")
            
            return result
            
        except Exception as e:
            error_msg = f"收集费用失败: {str(e)}"
            print(f"❌ {error_msg}")
            return {
                'success': False,
                'error': error_msg
            }
    
    def get_position(self, token_id: int) -> Dict:
        """
        获取位置信息
        
        Args:
            token_id: NFT Token ID
            
        Returns:
            位置信息
        """
        try:
            position = self.position_manager.functions.positions(token_id).call()
            
            return {
                'token_id': token_id,
                'nonce': position[0],
                'operator': position[1],
                'token0': position[2],
                'token1': position[3],
                'tickSpacing': position[4],
                'tickLower': position[5],
                'tickUpper': position[6],
                'liquidity': position[7],
                'feeGrowthInside0LastX128': position[8],
                'feeGrowthInside1LastX128': position[9],
                'tokensOwed0': position[10],
                'tokensOwed1': position[11]
            }
        except Exception as e:
            print(f"获取位置信息失败: {e}")
            return {}
    
    def _get_token_info(self, token_address: str) -> Dict:
        """获取代币信息"""
        token_contract = self.w3.eth.contract(
            address=Web3.to_checksum_address(token_address),
            abi=ERC20_ABI
        )
        
        try:
            symbol = token_contract.functions.symbol().call()
            decimals = token_contract.functions.decimals().call()
            return {
                'symbol': symbol,
                'decimals': decimals,
                'address': token_address
            }
        except:
            return {
                'symbol': 'UNKNOWN',
                'decimals': 18,
                'address': token_address
            }
    
    def _get_token_symbol(self, token_address: str) -> str:
        """获取代币符号"""
        info = self._get_token_info(token_address)
        return info['symbol']
    
    def _check_balance_and_approve(self, token_address: str, token_info: Dict, amount: int, spender: str):
        """检查余额并授权代币"""
        token_contract = self.w3.eth.contract(
            address=token_address,
            abi=ERC20_ABI
        )
        
        balance = token_contract.functions.balanceOf(self.account.address).call()
        if balance < amount:
            required = amount / (10 ** token_info['decimals'])
            current = balance / (10 ** token_info['decimals'])
            raise ValueError(f"{token_info['symbol']} 余额不足: 需要 {required}, 当前 {current}")
        
        allowance = token_contract.functions.allowance(self.account.address, spender).call()
        if allowance < amount:
            print(f"   授权 {token_info['symbol']}...")
            approve_tx = token_contract.functions.approve(spender, amount).build_transaction(
                self._get_tx_params()
            )
            self._send_transaction(approve_tx)
            print(f"   ✅ {token_info['symbol']} 授权成功")
    
    def _parse_mint_result(self, receipt) -> Optional[int]:
        """解析 Mint 结果获取 tokenId"""
        # 简化实现，实际需要解析事件日志
        return None
    
    def _get_tx_params(self) -> Dict:
        """获取交易参数"""
        return {
            'from': self.account.address,
            'nonce': self.w3.eth.get_transaction_count(self.account.address),
            'gasPrice': self.w3.eth.gas_price,
            'chainId': 8453 if self.network == 'mainnet' else 84532
        }
    
    def _send_transaction(self, transaction: Dict) -> Dict:
        """发送交易"""
        try:
            transaction['gas'] = self.w3.eth.estimate_gas(transaction)
            signed_txn = self.w3.eth.account.sign_transaction(transaction, self.private_key)
            tx_hash = self.w3.eth.send_raw_transaction(signed_txn.rawTransaction)
            
            print("   ⏳ 等待交易确认...")
            receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)
            
            explorer_url = f"https://basescan.org/tx/{tx_hash.hex()}"
            
            if receipt.status == 1:
                return {
                    'success': True,
                    'tx_hash': tx_hash.hex(),
                    'gas_used': receipt.gasUsed,
                    'explorer_url': explorer_url,
                    'receipt': dict(receipt)
                }
            else:
                return {
                    'success': False,
                    'tx_hash': tx_hash.hex(),
                    'explorer_url': explorer_url,
                    'error': '交易失败'
                }
                
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }


# 使用示例
def comprehensive_examples():
    """完整的集中性流动性使用案例"""
    
    # 初始化
    cl = ConcentratedLiquidity(network="mainnet")
    
    # 常用代币地址
    TOKENS = {
        'WETH': '0x4200000000000000000000000000000000000006',
        'USDC': '0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913',
        'DAI': '0x50c5725949A6F0c72E6C4a641F24049A917DB0Cb',
        'AERO': '0x940181a94A35A4569E4529A3CDfB74e38FD98631',
        'cbETH': '0x2Ae3F1Ec7F1F5012CFEab0185bfc7aa3cf0DEc22'
    }
    
    # 获取代币信息
    token_info = {}
    for symbol, address in TOKENS.items():
        info = cl._get_token_info(address)
        token_info[symbol] = info
        print(f"   {symbol}: {info['symbol']} ({info['decimals']} decimals)")
    
    print("\n" + "="*80)
    print("🎯 Aerodrome 集中性流动性完整使用案例")
    print("="*80)
    
    # 案例1: 创建新的流动性位置
    print("\n1. 📈 创建新的集中性流动性位置")
    print("-" * 50)
    
    # 计算参数
    current_price = 3500  # WETH/USDC 价格
    tick_spacing = 60
    amount_eth = 0.1
    amount_usdc = 350
    
    # 计算最小单位数量
    eth_amount_units = int(amount_eth * (10 ** token_info['WETH']['decimals']))
    usdc_amount_units = int(amount_usdc * (10 ** token_info['USDC']['decimals']))
    
    # 计算滑点保护 (2% 滑点)
    slippage = 0.02
    eth_min_units = int(eth_amount_units * (1 - slippage))
    usdc_min_units = int(usdc_amount_units * (1 - slippage))
    
    # 计算 sqrtPriceX96 (用于池子初始化)
    sqrt_price_x96 = cl.calculate_sqrt_price_x96(
        current_price, 
        token_info['WETH']['decimals'], 
        token_info['USDC']['decimals']
    )
    
    # 计算价格区间 (±10% 范围)
    tick_lower, tick_upper = cl.calculate_ticks(current_price, 10.0, tick_spacing)
    
    print(f"   代币对: WETH/USDC")
    print(f"   当前价格: {current_price}")
    print(f"   投入金额: {amount_eth} WETH + {amount_usdc} USDC")
    print(f"   价格区间: ±10%")
    print(f"   Tick 区间: [{tick_lower}, {tick_upper}]")
    print(f"   滑点保护: {slippage*100}%")
    
    print(f"\n   执行代码:")
    print(f"""    
    result = cl.mint(
        token0="{TOKENS['WETH']}",
        token1="{TOKENS['USDC']}",
        tickSpacing={tick_spacing},
        tick_lower={tick_lower},
        tick_upper={tick_upper},
        amount0_desired={eth_amount_units},
        amount1_desired={usdc_amount_units},
        amount0_min={eth_min_units},
        amount1_min={usdc_min_units},
        sqrtPriceX96={sqrt_price_x96}
    )
    """)
    
    # 案例2: 向现有池子添加流动性
    print("\n2. 📊 向现有池子添加流动性")
    print("-" * 50)
    
    # 假设的现有池子地址
    existing_pool = "0xb2cc224c1c9fee385f8ad6a55b4d94e92359dc59"  # WETH/USDC CL 池
    
    amount_eth_2 = 0.05
    amount_usdc_2 = 175
    
    eth_amount_units_2 = int(amount_eth_2 * (10 ** token_info['WETH']['decimals']))
    usdc_amount_units_2 = int(amount_usdc_2 * (10 ** token_info['USDC']['decimals']))
    eth_min_units_2 = int(eth_amount_units_2 * (1 - slippage))
    usdc_min_units_2 = int(usdc_amount_units_2 * (1 - slippage))
    
    print(f"   池子地址: {existing_pool}")
    print(f"   增加金额: {amount_eth_2} WETH + {amount_usdc_2} USDC")
    print(f"   使用相同价格区间")
    
    print(f"\n   执行代码:")
    print(f"""    
    result = cl.mint(
        token0="{TOKENS['WETH']}",
        token1="{TOKENS['USDC']}",
        tickSpacing={tick_spacing},
        tick_lower={tick_lower},
        tick_upper={tick_upper},
        amount0_desired={eth_amount_units_2},
        amount1_desired={usdc_amount_units_2},
        amount0_min={eth_min_units_2},
        amount1_min={usdc_min_units_2}
        # 不提供 sqrtPriceX96，使用现有池子
    )
    """)
    
    # 案例3: 增加已有位置的流动性
    print("\n3. 🔼 增加已有位置的流动性")
    print("-" * 50)
    
    token_id_example = 123  # 假设的 NFT Token ID
    
    increase_eth = 0.02
    increase_usdc = 70
    
    increase_eth_units = int(increase_eth * (10 ** token_info['WETH']['decimals']))
    increase_usdc_units = int(increase_usdc * (10 ** token_info['USDC']['decimals']))
    increase_eth_min = int(increase_eth_units * (1 - slippage))
    increase_usdc_min = int(increase_usdc_units * (1 - slippage))
    
    print(f"   Token ID: {token_id_example}")
    print(f"   增加金额: {increase_eth} WETH + {increase_usdc} USDC")
    
    print(f"\n   执行代码:")
    print(f"""    
    result = cl.increase_liquidity(
        token_id={token_id_example},
        amount0_desired={increase_eth_units},
        amount1_desired={increase_usdc_units},
        amount0_min={increase_eth_min},
        amount1_min={increase_usdc_min}
    )
    """)
    
    # 案例4: 减少流动性
    print("\n4. 🔽 减少流动性")
    print("-" * 50)
    
    liquidity_to_remove = 1000  # 要减少的流动性数量
    
    print(f"   Token ID: {token_id_example}")
    print(f"   减少流动性: {liquidity_to_remove}")
    print(f"   接受任何数量的代币返还")
    
    print(f"\n   执行代码:")
    print(f"""    
    result = cl.decrease_liquidity(
        token_id={token_id_example},
        liquidity={liquidity_to_remove},
        amount0_min=0,  # 接受任何数量
        amount1_min=0   # 接受任何数量
    )
    """)
    
    # 案例5: 收集费用
    print("\n5. 💰 收集累积的费用")
    print("-" * 50)
    
    print(f"   Token ID: {token_id_example}")
    print(f"   收集所有累积的费用")
    
    print(f"\n   执行代码:")
    print(f"""    
    result = cl.collect(
        token_id={token_id_example},
        recipient=None,  # 发送到当前钱包
        amount0_max=2**128-1,  # 最大可能值
        amount1_max=2**128-1   # 最大可能值
    )
    """)
    
    # 案例6: 查询和管理位置
    print("\n6. 📋 查询和管理流动性位置")
    print("-" * 50)
    
    print(f"   获取用户所有位置:")
    print(f"""    
    positions = cl.get_user_positions()
    for position in positions:
        print(f"位置 {{position['token_id']}}:")
        print(f"  代币: {{cl._get_token_symbol(position['token0'])}}/{{cl._get_token_symbol(position['token1'])}}")
        print(f"  流动性: {{position['liquidity']}}")
        print(f"  价格区间: [{{position['tickLower']}}, {{position['tickUpper']}}]")
        print(f"  待收费用: {{position['tokensOwed0']}}, {{position['tokensOwed1']}}")
    """)
    
    print(f"\n   查询特定位置:")
    print(f"""    
    position_info = cl.get_position({token_id_example})
    if position_info:
        print(f"位置详情: {{position_info}}")
    """)
    
    # 案例7: 不同代币对的流动性提供
    print("\n7. 🔄 不同代币对的流动性策略")
    print("-" * 50)
    
    # AERO/ETH 对
    aero_eth_price = 0.0005  # AERO/ETH 价格
    amount_aero = 1000
    amount_eth_3 = 0.5
    
    aero_amount_units = int(amount_aero * (10 ** token_info['AERO']['decimals']))
    eth_amount_units_3 = int(amount_eth_3 * (10 ** token_info['WETH']['decimals']))
    
    aero_min_units = int(aero_amount_units * (1 - slippage))
    eth_min_units_3 = int(eth_amount_units_3 * (1 - slippage))
    
    sqrt_price_aero_eth = cl.calculate_sqrt_price_x96(
        aero_eth_price,
        token_info['AERO']['decimals'],
        token_info['WETH']['decimals']
    )
    
    tick_lower_aero, tick_upper_aero = cl.calculate_ticks(aero_eth_price, 20.0, 60)  # ±20% 更宽范围
    
    print(f"   代币对: AERO/ETH (波动性较高)")
    print(f"   价格: {aero_eth_price}")
    print(f"   投入: {amount_aero} AERO + {amount_eth_3} ETH")
    print(f"   价格区间: ±20% (更宽范围应对高波动)")
    print(f"   Tick 区间: [{tick_lower_aero}, {tick_upper_aero}]")
    
    print(f"\n   执行代码:")
    print(f"""    
    result = cl.mint(
        token0="{TOKENS['AERO']}",
        token1="{TOKENS['WETH']}",
        tickSpacing=60,
        tick_lower={tick_lower_aero},
        tick_upper={tick_upper_aero},
        amount0_desired={aero_amount_units},
        amount1_desired={eth_amount_units_3},
        amount0_min={aero_min_units},
        amount1_min={eth_min_units_3},
        sqrtPriceX96={sqrt_price_aero_eth}
    )
    """)
    
    # 案例8: 批量操作和监控
    print("\n8. 🎛️ 批量操作和监控")
    print("-" * 50)
    
    print(f"   批量收集所有位置的费用:")
    print(f"""    
    positions = cl.get_user_positions()
    for position in positions:
        print(f"收集位置 {{position['token_id']}} 的费用...")
        result = cl.collect(
            token_id=position['token_id'],
            amount0_max=2**128-1,
            amount1_max=2**128-1
        )
        if result['success']:
            print(f"✅ 费用收集成功")
        else:
            print(f"❌ 失败: {{result['error']}}")
    """)
    
    print(f"\n   监控位置性能:")
    print(f"""    
    def monitor_positions(cl_manager):
        positions = cl_manager.get_user_positions()
        total_fees = 0
        
        for position in positions:
            token0_symbol = cl_manager._get_token_symbol(position['token0'])
            token1_symbol = cl_manager._get_token_symbol(position['token1'])
            fees_0 = position['tokensOwed0'] / (10 ** cl_manager._get_token_info(position['token0'])['decimals'])
            fees_1 = position['tokensOwed1'] / (10 ** cl_manager._get_token_info(position['token1'])['decimals'])
            
            print(f"{{token0_symbol}}/{{token1_symbol}} - 待收费用: {{fees_0:.6f}} {{token0_symbol}} + {{fees_1:.6f}} {{token1_symbol}}")
            total_fees += fees_0 + fees_1
        
        print(f"总待收费用价值: ~{{total_fees:.2f}} USD")
        
        # 自动收集超过阈值的费用
        if total_fees > 10:  # 如果费用超过 $10
            print("费用达到阈值，自动收集中...")
            # 执行收集逻辑
    
    # 定期执行监控
    monitor_positions(cl)
    """)
    
    # 总结和最佳实践
    print("\n9. 📚 最佳实践总结")
    print("-" * 50)
    print("   ✅ 价格区间策略:")
    print("      - 稳定币对: ±5-10% 窄范围")
    print("      - 波动币对: ±20-50% 宽范围")
    print("      - 高波动对: ±50-100% 更宽范围")
    
    print("\n   ✅ 风险管理:")
    print("      - 设置合理的滑点保护 (1-5%)")
    print("      - 定期收集费用")
    print("      - 监控无常损失")
    print("      - 分散到多个价格区间")
    
    print("\n   ✅ Gas 优化:")
    print("      - 批量操作减少交易次数")
    print("      - 在 Gas 价格低时执行")
    print("      - 使用合理的截止时间")
    
    print("\n   ⚠️ 注意事项:")
    print("      - 确保代币余额充足")
    print("      - 检查授权状态")
    print("      - 验证价格区间有效性")
    print("      - 注意网络拥堵情况")


def calculate_sqrt_price_x96(price: float, token0_decimals: int, token1_decimals: int) -> int:
    """计算 sqrtPriceX96"""
    adjusted_price = price * (10 ** token1_decimals) / (10 ** token0_decimals)
    sqrt_price = math.sqrt(adjusted_price)
    sqrt_price_x96 = int(sqrt_price * (2 ** 96))
    return sqrt_price_x96


def calculate_ticks(current_price: float, range_percent: float, tick_spacing: int) -> Tuple[int, int]:
    """计算价格区间 ticks"""
    price_lower = current_price * (1 - range_percent / 200)
    price_upper = current_price * (1 + range_percent / 200)
    
    tick_lower = int(math.log(price_lower) / math.log(1.0001))
    tick_upper = int(math.log(price_upper) / math.log(1.0001))
    
    tick_lower = (tick_lower // tick_spacing) * tick_spacing
    tick_upper = (tick_upper // tick_spacing) * tick_spacing
    
    return tick_lower, tick_upper


# 添加到 ConcentratedLiquidity 类的方法
def add_utility_methods_to_class():
    """为 ConcentratedLiquidity 类添加工具方法"""
    
    def calculate_sqrt_price_x96(self, price: float, token0_decimals: int, token1_decimals: int) -> int:
        adjusted_price = price * (10 ** token1_decimals) / (10 ** token0_decimals)
        sqrt_price = math.sqrt(adjusted_price)
        return int(sqrt_price * (2 ** 96))
    
    def calculate_ticks(self, current_price: float, range_percent: float, tick_spacing: int) -> Tuple[int, int]:
        price_lower = current_price * (1 - range_percent / 200)
        price_upper = current_price * (1 + range_percent / 200)
        
        tick_lower = int(math.log(price_lower) / math.log(1.0001))
        tick_upper = int(math.log(price_upper) / math.log(1.0001))
        
        return (
            (tick_lower // tick_spacing) * tick_spacing,
            (tick_upper // tick_spacing) * tick_spacing
        )
    
    # 将这些方法添加到类中
    ConcentratedLiquidity.calculate_sqrt_price_x96 = calculate_sqrt_price_x96
    ConcentratedLiquidity.calculate_ticks = calculate_ticks


if __name__ == "__main__":
    # 添加工具方法到类
    add_utility_methods_to_class()
    
    # 运行完整案例
    comprehensive_examples()
    
    print("\n" + "="*80)
    print("📝 注意: 所有示例代码都已注释，取消注释并填入实际参数后即可执行")
    print("请确保:")
    print("  1. 私钥已正确设置")
    print("  2. 代币余额充足") 
    print("  3. 理解集中性流动性的风险")
    print("="*80)

