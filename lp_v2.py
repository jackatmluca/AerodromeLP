import os
import requests
from web3 import Web3
from typing import Dict, Optional, Tuple
from dotenv import load_dotenv
from abis import ROUTER_ABI, ERC20_ABI, POOL_ABI, CLPOOL_ABI

# 加载环境变量
load_dotenv()

class AerodromeV2Liquidity:
    """
    Aerodrome V2 流动性管理
    支持指定交易对的添加和移除流动性操作
    """
    
    def __init__(self, network: str = "mainnet", private_key: str = None):
        self.network = network
        
        # 网络配置
        self.RPC_URLS = { 'mainnet': 'https://lb.drpc.org/base/Ais_qY1vsEmZjQcXcYVk_Pejdy7njvQR8IwwzltYSRe_' }

        # 合约地址
        self.CONTRACTS = {
            'mainnet': {
                'ROUTER': Web3.to_checksum_address('0xcF77a3Ba9A5CA399B7c97c74d54e5b1Beb874E43'),
                'FACTORY': Web3.to_checksum_address('0x420DD381b31aEf6683db6B902084cB0FFECe40Da'),
            }
        }
        
        # 代币配置， 更多token信息可以通过sugar-sdk获取
        self.TOKENS = {
            'USDC': {
                'address': Web3.to_checksum_address('0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913'),
                'decimals': 6,
                'name': 'USD Coin'
            },
            'DAI': {
                'address': Web3.to_checksum_address('0x50c5725949A6F0c72E6C4a641F24049A917DB0Cb'),
                'decimals': 18,
                'name': 'Dai Stablecoin'
            },
            'ETH': {
                'address': Web3.to_checksum_address('0x4200000000000000000000000000000000000006'),
                'decimals': 18,
                'name': 'Ethereum'
            },
            'WETH': {
                'address': Web3.to_checksum_address('0x4200000000000000000000000000000000000006'),
                'decimals': 18,
                'name': 'Wrapped Ethereum'
            },
            'AERO': {
                'address': Web3.to_checksum_address('0x940181a94A35A4569E4529A3CDfB74e38FD98631'),
                'decimals': 18,
                'name': 'Aerodrome'
            }
        }
        
        # 初始化 Web3
        self.w3 = Web3(Web3.HTTPProvider(self.RPC_URLS[network]))
        if not self.w3.is_connected():
            raise Exception(f"无法连接到 {network} 网络")
        
        # 设置账户
        self.private_key = private_key or os.getenv('SUGAR_PK')
        if not self.private_key:
            raise Exception("请提供私钥或设置 SUGAR_PK 环境变量")

        self.account = self.w3.eth.account.from_key(self.private_key)
        
        # 初始化合约
        self.router = self.w3.eth.contract(
            address=self.CONTRACTS[network]['ROUTER'],
            abi=self._get_router_abi()
        )
        
        print(f"✅ Aerodrome 流动性管理器初始化成功")
        print(f"   网络: {network}")
        print(f"   地址: {self.account.address}")
    
        """Pair 合约 ABI"""
        return [
            {
                "constant": True,
                "inputs": [],
                "name": "token0",
                "outputs": [{"name": "", "type": "address"}],
                "type": "function"
            },
            {
                "constant": True,
                "inputs": [],
                "name": "token1",
                "outputs": [{"name": "", "type": "address"}],
                "type": "function"
            },
            {
                "constant": True,
                "inputs": [],
                "name": "stable",
                "outputs": [{"name": "", "type": "bool"}],
                "type": "function"
            },
            {
                "constant": True,
                "inputs": [],
                "name": "totalSupply",
                "outputs": [{"name": "", "type": "uint256"}],
                "type": "function"
            },
            {
                "constant": True,
                "inputs": [{"name": "account", "type": "address"}],
                "name": "balanceOf",
                "outputs": [{"name": "", "type": "uint256"}],
                "type": "function"
            }
        ]
    
    def add_liquidity(
        self,
        token_a: str,
        token_b: str,
        amount_a: float,
        amount_b: float,
        stable: bool = True,
        slippage: float = 1.0,
        recipient: str = None
    ) -> Dict:
        """
        添加流动性到指定交易对
        
        Args:
            token_a: 代币A符号 (如 'USDC')
            token_b: 代币B符号 (如 'DAI')
            amount_a: 代币A数量
            amount_b: 代币B数量
            stable: 是否为稳定币池，Sugar-sdk的pool中包含该字段
            slippage: 滑点容忍度 (%)
            recipient: LP Token 接收地址
            
        Returns:
            交易结果字典
        """
        try:
            print(f"\n🚀 开始添加流动性: {token_a}/{token_b}")
            print(f"   类型: {'稳定币池' if stable else '波动币池'}")
            print(f"   数量: {amount_a} {token_a} + {amount_b} {token_b}")
            print(f"   滑点: {slippage}%")
            
            # 验证代币符号
            if token_a not in self.TOKENS:
                raise ValueError(f"不支持的代币: {token_a}")
            if token_b not in self.TOKENS:
                raise ValueError(f"不支持的代币: {token_b}")
            
            # 获取代币信息
            token_a_info = self.TOKENS[token_a]
            token_b_info = self.TOKENS[token_b]
            
            # 转换数量为最小单位
            amount_a_units = int(amount_a * (10 ** token_a_info['decimals']))
            amount_b_units = int(amount_b * (10 ** token_b_info['decimals']))
            
            # 计算最小接受数量
            slippage_factor = 1 - (slippage / 100)
            amount_a_min = int(amount_a_units * slippage_factor)
            amount_b_min = int(amount_b_units * slippage_factor)
            
            # 设置接收地址和截止时间
            to_address = recipient or self.account.address
            deadline = self.w3.eth.get_block('latest')['timestamp'] + 1200  # 20分钟
            
            print(f"   最小接受: {amount_a_min} {token_a}, {amount_b_min} {token_b}")
            
            # 检查余额并授权代币
            self._check_balance_and_approve(token_a, token_a_info, amount_a_units)
            self._check_balance_and_approve(token_b, token_b_info, amount_b_units)
            
            # 构建添加流动性交易
            transaction = self.router.functions.addLiquidity(
                token_a_info['address'],
                token_b_info['address'],
                stable,
                amount_a_units,
                amount_b_units,
                amount_a_min,
                amount_b_min,
                to_address,
                deadline
            ).build_transaction(self._get_tx_params())
            
            # 发送交易
            result = self._send_transaction(transaction)
            
            if result['success']:
                print(f"✅ 流动性添加成功!")
                print(f"   交易哈希: {result['tx_hash']}")
                print(f"   查看: {result['explorer_url']}")
            else:
                print(f"❌ 流动性添加失败: {result['error']}")
            
            return result
            
        except Exception as e:
            error_msg = f"添加流动性失败: {str(e)}"
            print(f"❌ {error_msg}")
            return {
                'success': False,
                'error': error_msg
            }
    
    def remove_liquidity(
        self,
        token_a: str,
        token_b: str,
        stable: bool = True,
        lp_token_amount: float = None,
        slippage: float = 1.0,
        recipient: str = None
    ) -> Dict:
        """
        从指定交易对移除流动性
        
        Args:
            token_a: 代币A符号
            token_b: 代币B符号
            stable: 是否为稳定币池
            lp_token_amount: LP Token 数量 (None表示移除全部)
            slippage: 滑点容忍度 (%)
            recipient: 代币接收地址
            
        Returns:
            交易结果字典
        """
        try:
            print(f"\n🗑️ 开始移除流动性: {token_a}/{token_b}")
            print(f"   类型: {'稳定币池' if stable else '波动币池'}")
            
            # 验证代币符号
            if token_a not in self.TOKENS:
                raise ValueError(f"不支持的代币: {token_a}")
            if token_b not in self.TOKENS:
                raise ValueError(f"不支持的代币: {token_b}")
            
            # 获取代币信息
            token_a_info = self.TOKENS[token_a]
            token_b_info = self.TOKENS[token_b]
            
            # 获取交易对地址
            pair_address = self.router.functions.getPair(
                token_a_info['address'],
                token_b_info['address'],
                stable
            ).call()
            
            if pair_address == '0x0000000000000000000000000000000000000000':
                raise ValueError(f"未找到 {token_a}/{token_b} 交易对")
            
            print(f"   交易对地址: {pair_address}")
            
            # 获取 LP Token 余额
            pair_contract = self.w3.eth.contract(
                address=pair_address,
                abi=POOL_ABI
            )
            
            lp_balance = pair_contract.functions.balanceOf(self.account.address).call()
            
            if lp_balance == 0:
                raise ValueError(f"没有 {token_a}/{token_b} 的 LP Token 余额")
            
            # 确定要移除的 LP Token 数量
            if lp_token_amount is None:
                # 移除全部
                lp_amount_units = lp_balance
                lp_token_amount = lp_balance / (10 ** 18)  # LP Token 通常18位小数
            else:
                # 移除指定数量
                lp_amount_units = int(lp_token_amount * (10 ** 18))
                if lp_amount_units > lp_balance:
                    raise ValueError(f"LP Token 余额不足: 需要 {lp_token_amount}, 当前 {lp_balance / (10 ** 18)}")
            
            print(f"   移除 LP Token: {lp_token_amount}")
            
            # 估算能获得的代币数量
            expected_a, expected_b = self.router.functions.quoteRemoveLiquidity(
                token_a_info['address'],
                token_b_info['address'],
                stable,
                lp_amount_units
            ).call()
            
            expected_a_human = expected_a / (10 ** token_a_info['decimals'])
            expected_b_human = expected_b / (10 ** token_b_info['decimals'])
            
            print(f"   预计获得: {expected_a_human:.6f} {token_a} 和 {expected_b_human:.6f} {token_b}")
            
            # 计算最小接受数量
            slippage_factor = 1 - (slippage / 100)
            amount_a_min = int(expected_a * slippage_factor)
            amount_b_min = int(expected_b * slippage_factor)
            
            print(f"   最小接受: {amount_a_min} {token_a}, {amount_b_min} {token_b}")
            
            # 授权 LP Token
            self._approve_token(pair_address, self.CONTRACTS[self.network]['ROUTER'], lp_amount_units, f"{token_a}/{token_b} LP")
            
            # 设置接收地址和截止时间
            to_address = recipient or self.account.address
            deadline = self.w3.eth.get_block('latest')['timestamp'] + 1200
            
            # 构建移除流动性交易
            transaction = self.router.functions.removeLiquidity(
                token_a_info['address'],
                token_b_info['address'],
                stable,
                lp_amount_units,
                amount_a_min,
                amount_b_min,
                to_address,
                deadline
            ).build_transaction(self._get_tx_params())
            
            # 发送交易
            result = self._send_transaction(transaction)
            
            if result['success']:
                print(f"✅ 流动性移除成功!")
                print(f"   交易哈希: {result['tx_hash']}")
                print(f"   查看: {result['explorer_url']}")
            else:
                print(f"❌ 流动性移除失败: {result['error']}")
            
            return result
            
        except Exception as e:
            error_msg = f"移除流动性失败: {str(e)}"
            print(f"❌ {error_msg}")
            return {
                'success': False,
                'error': error_msg
            }
    
    def get_token_balance(self, token_symbol: str) -> float:
        """获取代币余额"""
        if token_symbol not in self.TOKENS:
            raise ValueError(f"不支持的代币: {token_symbol}")
        
        token_info = self.TOKENS[token_symbol]
        token_contract = self.w3.eth.contract(
            address=token_info['address'],
            abi=ERC20_ABI
        )
        
        balance = token_contract.functions.balanceOf(self.account.address).call()
        return balance / (10 ** token_info['decimals'])
    
    def get_lp_balance(self, token_a: str, token_b: str, stable: bool = True) -> float:
        """获取指定交易对的 LP Token 余额"""
        if token_a not in self.TOKENS or token_b not in self.TOKENS:
            raise ValueError("不支持的代币")
        
        token_a_info = self.TOKENS[token_a]
        token_b_info = self.TOKENS[token_b]
        
        # 获取交易对地址
        pair_address = self.router.functions.getPair(
            token_a_info['address'],
            token_b_info['address'],
            stable
        ).call()
        
        if pair_address == '0x0000000000000000000000000000000000000000':
            return 0.0
        
        # 获取 LP Token 余额
        pair_contract = self.w3.eth.contract(
            address=pair_address,
            abi=POOL_ABI      
        )
        
        lp_balance = pair_contract.functions.balanceOf(self.account.address).call()
        return lp_balance / (10 ** 18)  # LP Token 通常18位小数
    
    def _check_balance_and_approve(self, token_symbol: str, token_info: Dict, amount: int):
        """检查余额并授权代币"""
        token_contract = self.w3.eth.contract(
            address=token_info['address'],
            abi=ERC20_ABI
        )
        
        # 检查余额
        balance = token_contract.functions.balanceOf(self.account.address).call()
        if balance < amount:
            required = amount / (10 ** token_info['decimals'])
            current = balance / (10 ** token_info['decimals'])
            raise ValueError(f"{token_symbol} 余额不足: 需要 {required}, 当前 {current}")
        
        # 检查并授权
        current_allowance = token_contract.functions.allowance(
            self.account.address, self.CONTRACTS[self.network]['ROUTER']
        ).call()
        
        if current_allowance < amount:
            print(f"   授权 {token_symbol}...")
            approve_tx = token_contract.functions.approve(
                self.CONTRACTS[self.network]['ROUTER'], amount
            ).build_transaction(self._get_tx_params())
            
            self._send_transaction(approve_tx)
            print(f"   ✅ {token_symbol} 授权成功")
    
    def _approve_token(self, token_address: str, spender: str, amount: int, token_name: str):
        """授权代币"""
        token_contract = self.w3.eth.contract(
            address=token_address,
            abi=ERC20_ABI     
        )
        
        current_allowance = token_contract.functions.allowance(self.account.address, spender).call()
        if current_allowance >= amount:
            return
        
        print(f"   授权 {token_name}...")
        approve_tx = token_contract.functions.approve(spender, amount).build_transaction(
            self._get_tx_params()
        )
        self._send_transaction(approve_tx)
        print(f"   ✅ {token_name} 授权成功")
    
    def _get_tx_params(self) -> Dict:
        """获取交易参数"""
        return {
            'from': self.account.address,
            'nonce': self.w3.eth.get_transaction_count(self.account.address),
            'gasPrice': self.w3.eth.gas_price,
            'chainId': 8453 # Base 主网 Chain ID
        }
    
    def _send_transaction(self, transaction: Dict) -> Dict:
        """发送交易"""
        try:
            # 估算 Gas
            transaction['gas'] = self.w3.eth.estimate_gas(transaction)
            
            # 签名并发送
            signed_txn = self.w3.eth.account.sign_transaction(transaction, self.private_key)
            tx_hash = self.w3.eth.send_raw_transaction(signed_txn.rawTransaction)
            
            # 等待确认
            print("   ⏳ 等待交易确认...")
            receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)
            
            explorer_url = f"https://basescan.org/tx/{tx_hash.hex()}"
            
            if receipt.status == 1:
                return {
                    'success': True,
                    'tx_hash': tx_hash.hex(),
                    'gas_used': receipt.gasUsed,
                    'explorer_url': explorer_url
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
def main():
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
    
   

if __name__ == "__main__":
    main()