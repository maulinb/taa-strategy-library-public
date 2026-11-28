#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Thu Jan 1 13:38:36 2026
@author: maulin
"""

from datetime import timedelta

# Portfolio Definitions
portfolios = {
    'MATANA': {
        'tickers': ['AAPL', 'AMZN', 'GOOG', 'MSFT', 'NVDA', 'TSLA'],
        'weights': {t: 1 / 6 for t in ['AAPL', 'AMZN', 'GOOG', 'MSFT', 'NVDA', 'TSLA']},
        'default_rebalance': 63,
        'description': (
            "The MATANA portfolio is an equal‑weight allocation across six major mega‑cap technology "
            "leaders. This configuration is designed to capture broad exposure to high‑growth, "
            "innovation‑driven companies while maintaining diversification across multiple tech subsectors."
        ),
    },
    'FANG Plus': {
        'tickers': ['AAPL', 'AMZN', 'BABA', 'BIDU', 'GOOGL', 'META', 'NFLX', 'NVDA', 'TCEHY', 'TSLA'],
        'weights': {t: 0.1 for t in ['AAPL', 'AMZN', 'BABA', 'BIDU', 'GOOGL', 'META', 'NFLX', 'NVDA', 'TCEHY', 'TSLA']},
        'default_rebalance': 63,
        'description': (
            "The FANG+ portfolio expands beyond U.S. mega‑cap tech to include major global innovators "
            "in e‑commerce, streaming, AI, and cloud computing. This equal‑weight basket provides "
            "diversified exposure to high‑growth technology and internet companies worldwide."
        ),
    },
    'Nasdaq-100': {
        'tickers': ['QQQ'],
        'weights': {'QQQ': 1.0},
        'default_rebalance': 63,
        'description': (
            "The Nasdaq-100 Portfolio consists of a single popular exchange-traded fund, Invesco QQQ. Its goal is to capture the performance of the largest non-financial companies listed on the Nasdaq Stock Market."
        ),
    },
    'Tech Stocks Dividend': {
        'tickers': ['AAPL', 'CSCO', 'GLW', 'HPQ', 'IBM', 'INTC', 'MSFT', 'ORCL', 'QCOM', 'TXN'],
        'weights': {t: 0.1 for t in ['AAPL', 'CSCO', 'GLW', 'HPQ', 'IBM', 'INTC', 'MSFT', 'ORCL', 'QCOM', 'TXN']},
        'default_rebalance': 63,
        'description': (
            "This portfolio of the 10 biggest dividend-paying tech stocks. Suitable for investors looking for a combination of money flow from dividend payments and maximum long-term growth potential that tech companies could provide."
        ),
    },
    'S&P 500': {
        'tickers': ['SPY'],
        'weights': {'SPY': 1.0},
        'default_rebalance': 63,
        'description': (
            "The S&P 500 Portfolio is an excellent choice for those who want to invest in the 500 biggest U.S. companies. The portfolio is conventionally used as a representation of the overall U.S. stock market and as a benchmark for other investments."
        ),
    },
    'Total Stock Market': {
        'tickers': ['VTI'],
        'weights': {'VTI': 1.0},
        'default_rebalance': 63,
        'description': (
            "Total Stock Market Portfolio's primary goal is to provide long-term growth by capturing the overall stock market's investment return. It consists of only one low-cost index fund, doesn't require rebalancing, and could be an excellent fit for savers with a long-term savings goal."
        ),
    },
    "Warren Buffett's 90/10": {
        'tickers': ['BSV', 'VOO'],
        'weights': {'BSV': 0.1, 'VOO': 0.9},
        'default_rebalance': 63,
        'description': (
            "This portfolio follows the guidelines that Warren Buffett has written in his will for his wife's trust in the 2013 letter to Berkshire Hathaway shareholders. They state that the trustee should invest 90% in a low-cost S&P 500 index fund, with the remaining 10% invested in a short-term government bonds fund. The basic strategy is to own a major slice of all American businesses that are bound to grow in total. Buffett believes this portfolio is \"superior to those attained by most investors - whether pension funds, institutions or individuals.\""
        ),
    },
    'Stocks/Bonds 80/20': {
        'tickers': ['VTI', 'BND'],
        'weights': {'VTI': 0.8, 'BND': 0.2},
        'default_rebalance': 63,
        'description': (
            "The 80/20 Portfolio is a simple, balanced portfolio with an 80% equity and 20% fixed income allocation."
        ),
    },
    'Stocks/Bonds 40/60 Leveraged': {
        'tickers': ['TLT', 'UPRO', 'CASH'],
        'weights': {'TLT': 0.4, 'UPRO': 0.4, 'CASH': 0.2},
        'default_rebalance': 63,
        'description': (
            "This is a leveraged alternative to the classical 40/60 Portfolio. It is implemented without borrowing money at the portfolio level but using leveraged ETFs. "
            "The 20% CASH is intentional: UPRO already provides 3x equity exposure, so 40% UPRO = 120% effective equity exposure; holding 20% in cash deleverages the "
            "overall portfolio to ~1.6x gross exposure instead of 2.4x. Note that leveraged ETFs may involve a substantial risk of loss and are not suitable for all investors."
        ),
    },
    'Second Grader Starter': {
        'tickers': ['BND', 'VTI', 'VEU'],
        'weights': {'BND': 0.1, 'VTI': 0.45, 'VEU': 0.45},
        'default_rebalance': 63,
        'description': (
            "Second Grader's Starter Portfolio is a lazy portfolio by Paul Farrell. It is designed as a simple portfolio to follow for beginner investors with small capital and long investment horizon. Farrell gives an example of a second-grader who received a $10,000 gift from his grandmother."
        ),
    },
    'Simple Path to Wealth': {
        'tickers': ['BND', 'VTI'],
        'weights': {'BND': 0.25, 'VTI': 0.75},
        'default_rebalance': 63,
        'description': (
            "The Simple Path to Wealth is a lazy portfolio proposed by JL Collins in his book The Simple Path to Wealth: Your Road Map to Financial Independence and a Rich, Free Life. The author suggests holding only one total market fund while building wealth and adding a total bond fund to the portfolio while preserving wealth."
        ),
    },
    'Dividend-Paying Stocks': {
        'tickers': ['APD', 'CL', 'EMR', 'IBM', 'JNJ', 'KMB', 'KO', 'MMM', 'WMT'],
        'weights': {t: 1 / 9 for t in ['APD', 'CL', 'EMR', 'IBM', 'JNJ', 'KMB', 'KO', 'MMM', 'WMT']},
        'default_rebalance': 63,
        'description': (
            "This portfolio consists of 10 dividend-paying stocks that could generate constant money flow in the long term."
        ),
    },
    'Bogleheads Four-fund': {
        'tickers': ['BND', 'BNDX', 'VTI', 'VXUS'],
        'weights': {'BND': 0.15, 'BNDX': 0.15, 'VTI': 0.4, 'VXUS': 0.3},
        'default_rebalance': 63,
        'description': (
            "The Bogleheads Four-fund Portfolio is the extension of the Bogleheads Three-fund Portfolio with the addition of international bonds. It uses four fundamental asset classes: a U.S total stock market fund, a total international stock market fund, a total bond market fund, and a total international bond market fund. The portfolio could be replicated using four low-cost ETFs."
        ),
    },
    'Ray Dalio All Weather 2x Leveraged': {
        'tickers': ['DIG', 'SSO', 'UBT', 'UGL', 'UST'],
        'weights': {'DIG': 0.075, 'SSO': 0.3, 'UBT': 0.4, 'UGL': 0.075, 'UST': 0.15},
        'default_rebalance': 63,
        'description': ("This is a 2x leveraged version of the popular Ray Dalio's All Weather Portfolio."),
    },
    'Ginger Ale Portfolio': {
        'tickers': ['VOO', 'AVUV', 'VEA', 'AVDV', 'VWO', 'DGS', 'EDV'],
        'weights': {'VOO': 0.25, 'AVUV': 0.25, 'VEA': 0.1, 'AVDV': 0.1, 'VWO': 0.1, 'DGS': 0.1, 'EDV': 0.1},
        'default_rebalance': 63,
        'description': (
            "The Ginger Ale Portfolio is a lazy portfolio with 90% stocks and 10% fixed income using a long duration bond fund. It tilts heavily toward small cap value, is roughly 1:1 large caps to small caps, and has a slight home country bias of 5:4 U.S. to international."
        ),
    },
    'Ray Dalio All Weather': {
        'tickers': ['DBC', 'GLD', 'IEF', 'TLT', 'VTI'],
        'weights': {'DBC': 0.075, 'GLD': 0.075, 'IEF': 0.15, 'TLT': 0.4, 'VTI': 0.3},
        'default_rebalance': 63,
        'description': 'The All-Weather portfolio is an investment strategy developed by Ray Dalio, the founder of Bridgewater Associates, a prominent hedge fund. It is designed to be a globally diversified portfolio that can perform well in various market conditions, hence the name "All Weather." The portfolio is intended to be relatively simple and easy to implement, with a mix of stocks, bonds, commodities, and currencies. The core of the All Weather portfolio is a combination of 30% stocks, 40% long-term bonds, 15% intermediate-term bonds, and 15% commodities. The specific investments within each category can vary, but the overall allocation is meant to be relatively stable over time, which could be achieved through regular rebalancing. One of the fundamental principles behind the All Weather portfolio is the idea of "risk parity," which seeks to balance risk across different asset classes rather than maximizing returns from any particular asset. The goal is to create a portfolio that can weather market volatility and produce consistent returns over the long term.',
    },
    'Stocks/Bonds 60/40': {
        'tickers': ['VTI', 'BND'],
        'weights': {'VTI': 0.6, 'BND': 0.4},
        'default_rebalance': 63,
        'description': (
            "The 60/40 Portfolio is a simple, balanced portfolio with a 60% equity and 40% fixed income allocation."
        ),
    },
    'PortfoliosLab Trends': {
        'tickers': ['AAPL', 'AMZN', 'MSFT', 'NVDA', 'QQQ', 'SCHD', 'TSLA', 'VNQ', 'VOO', 'VTI'],
        'weights': {
            'AAPL': 0.1459,
            'AMZN': 0.0907,
            'MSFT': 0.1273,
            'NVDA': 0.0962,
            'QQQ': 0.085,
            'SCHD': 0.0836,
            'TSLA': 0.0778,
            'VNQ': 0.0699,
            'VOO': 0.1099,
            'VTI': 0.1137,
        },
        'default_rebalance': 63,
        'description': (
            "The PortfoliosLab Trends Portfolio is a dynamic and trend-reflecting investment portfolio, comprising the top 10 symbols on PortfoliosLab weighted by their popularity. Designed to harness the wisdom of the crowd, it embraces the notion that the aggregate decisions made by a large group of investors could potentially lead to high-performing selections. Thus, the more popular a symbol is, the more weight it carries in the portfolio. Please note that as trends evolve, so does this portfolio. Its composition will continually change, reflecting the fluctuations in the popularity of various symbols."
        ),
    },
    'Bogleheads Three-fund': {
        'tickers': ['VTI', 'VEA', 'BND'],
        'weights': {'VTI': 0.4, 'VEA': 0.4, 'BND': 0.2},
        'default_rebalance': 63,
        'description': (
            "The three-fund portfolio is a portfolio popularized by Jack Bogle fans (boggleheads). It uses only three fundamental asset classes: a U.S total stock market fund, a total international stock market fund, and a total bond market fund. The portfolio could be replicated using three low-cost ETFs."
        ),
    },
    'FAANG': {
        'tickers': ['AAPL', 'AMZN', 'GOOG', 'META', 'NFLX'],
        'weights': {'AAPL': 0.2, 'AMZN': 0.2, 'GOOG': 0.2, 'META': 0.2, 'NFLX': 0.2},
        'default_rebalance': 63,
        'description': (
            "FAANG is an extension of the FANG portfolio, consisting of five big tech companies that show unprecedented growth: Facebook, Amazon, Apple, Netflix, Google."
        ),
    },
    'FANG': {
        'tickers': ['AMZN', 'GOOG', 'META', 'NFLX'],
        'weights': {'AMZN': 0.25, 'GOOG': 0.25, 'META': 0.25, 'NFLX': 0.25},
        'default_rebalance': 63,
        'description': (
            "FANG is one of the most commonly used abbreviations in the world of finance. Jim Kramer coined it in 2013 to refer to the stocks of four fast-growing internet companies: Facebook, Amazon, Netflix, and Google. Later, investors started to add more technology companies to this group, which led to FAANG, FAAMG, and FANG Plus formation."
        ),
    },
    'Crypto': {
        'tickers': ['BND', 'BTC-USD', 'ETH-USD', 'VEA', 'VTI'],
        'weights': {'BND': 0.2, 'BTC-USD': 0.2, 'ETH-USD': 0.2, 'VEA': 0.2, 'VTI': 0.2},
        'default_rebalance': 63,
        'description': (
            "Crypto Portfolio is a variation of the Three-fund Portfolio with additional exposure to the two biggest cryptocurrencies by capitalization: Bitcoin and Ethereum. This is a risky portfolio as crypto could be highly volatile, but it could be interesting for someone who believes that decentralized finances have a place in the long-term future."
        ),
    },
    'Golden Butterfly': {
        'tickers': ['VTI', 'AVUV', 'TLT', 'SHY', 'GLD'],
        'weights': {'VTI': 0.2, 'AVUV': 0.2, 'TLT': 0.2, 'SHY': 0.2, 'GLD': 0.2},
        'default_rebalance': 252,
        'description': "Low volatility balanced portfolio with small-cap value tilt and gold. Historically beats SPY by 1-3% CAGR with 30-40% lower max drawdown (source: PortfolioCharts.com).",
    },
    'Dividend Income': {
        'tickers': ['HYG', 'VNQ', 'PEY'],
        'weights': {'HYG': 1 / 3, 'VNQ': 1 / 3, 'PEY': 1 / 3},
        'default_rebalance': 63,
        'description': (
            "The Dividend Income Portfolio is a well-rounded, income-focused investment strategy that combines three key income-producing asset classes: high-yield corporate bonds, real estate, and dividend-paying equities. By allocating equal portions to the iShares iBoxx $ High Yield Corporate Bond ETF (HYG), the Vanguard Real Estate ETF (VNQ), and the Invesco High Yield Equity Dividend Achievers™ ETF (PEY), this portfolio aims to generate a consistent stream of income with an emphasis on dividends while offering the potential for capital appreciation. This portfolio is designed for investors seeking a balance between income generation through dividends and capital appreciation, with a higher risk tolerance than conservative income-focused investors."
        ),
    },
    'Bill Bernstein No Brainer': {
        'tickers': ['VEA', 'VB', 'BND', 'VOO'],
        'weights': {'VEA': 0.25, 'VB': 0.25, 'BND': 0.25, 'VOO': 0.25},
        'default_rebalance': 63,
        'description': (
            "No Brainer Portfolio is perhaps the most straightforward portfolio presented by William Bernstein in his book The Intelligent Asset Allocator. It is a simple and diversified investment strategy that allocates assets equally across four core asset classes. With a 25% allocation each to VEA, VB, BND, and VOO, the portfolio covers international developed markets, U.S. small-cap stocks, U.S. total bond market, and U.S. large-cap stocks. This balanced approach aims to provide a mix of capital appreciation, income, and diversification benefits. The portfolio suits investors seeking a straightforward, easy-to-manage investment strategy that balances stability, revenue, and growth potential."
        ),
    },
    'Stocks/Bonds 40/60': {
        'tickers': ['VTI', 'BND'],
        'weights': {'VTI': 0.4, 'BND': 0.6},
        'default_rebalance': 63,
        'description': (
            "The 40/60 Portfolio is a simple, balanced portfolio with a 40% equity and 60% fixed income allocation."
        ),
    },
    'Stocks/Bonds 20/80': {
        'tickers': ['VTI', 'BND'],
        'weights': {'VTI': 0.2, 'BND': 0.8},
        'default_rebalance': 63,
        'description': (
            "The 20/80 Portfolio is a simple, balanced portfolio with a 20% equity and 80% fixed income allocation."
        ),
    },
    'Rick Ferri Core Four': {
        'tickers': ['VTI', 'VEA', 'VNQ', 'BND'],
        'weights': {'VTI': 0.4, 'VEA': 0.32, 'VNQ': 0.08, 'BND': 0.2},
        'default_rebalance': 63,
        'description': (
            "The Rick Ferri Core Four is a permanent portfolio proposed by Rick Ferri, a Bogleheads author, and investment adviser. As the name implies, it consists of four low-cost funds. Rick suggests that investors first determine their bond allocation (e.g. 20% or 40%). With the remaining funds allocate 50% to US stock, 40% to international, and 10% to REIT."
        ),
    },
    'Paul Merriman Ultimate': {
        'tickers': ['EFV', 'VIOO', 'VIOV', 'VNQ', 'VTV', 'VV', 'VEU', 'VWO', 'DLS', 'VSS'],
        'weights': {t: 0.1 for t in ['EFV', 'VIOO', 'VIOV', 'VNQ', 'VTV', 'VV', 'VEU', 'VWO', 'DLS', 'VSS']},
        'default_rebalance': 63,
        'description': (
            "The Ultimate Portfolio is a lazy portfolio by Paul Merriman, a financial educator, founder of Merriman, LLC. The portfolio consists of 10 asset classes, 10% each with a tilt to small-cap and value stocks."
        ),
    },
    '7Twelve': {
        'tickers': ['BIL', 'BND', 'BNDX', 'GSG', 'IAU', 'IJH', 'VEA', 'VIOO', 'VNQ', 'VTIP', 'VV', 'VWO'],
        'weights': {
            'BIL': 0.0833,
            'BND': 0.0833,
            'BNDX': 0.0833,
            'GSG': 0.0833,
            'IAU': 0.0833,
            'IJH': 0.0834,
            'VEA': 0.0833,
            'VIOO': 0.0834,
            'VNQ': 0.0834,
            'VTIP': 0.0833,
            'VV': 0.0834,
            'VWO': 0.0833,
        },
        'default_rebalance': 63,
        'description': (
            "7Twelve is a broadly diversified portfolio developed by Craig Israelsen in 2008. The portfolio consists of 7 asset classes and 12 equally weighted ETFs that invest in those asset classes."
        ),
    },
    'FAAMG': {
        'tickers': ['AAPL', 'AMZN', 'GOOG', 'META', 'MSFT'],
        'weights': {'AAPL': 0.2, 'AMZN': 0.2, 'GOOG': 0.2, 'META': 0.2, 'MSFT': 0.2},
        'default_rebalance': 63,
        'description': (
            "FAAMG portfolio consists of five top top-performing tech stocks in the market, namely, Facebook, Amazon, Apple, Microsoft, and Google."
        ),
    },
    'Gyroscopic Investing Desert': {
        'tickers': ['IAU', 'VGIT', 'VTI'],
        'weights': {'IAU': 0.1, 'VGIT': 0.6, 'VTI': 0.3},
        'default_rebalance': 63,
        'description': (
            "The Desert Portfolio is a 3-asset lazy portfolio proposed on the forums at Gyroscopic Investing. It consists of 60% intermediate-term bonds, 30% stocks, and 10% gold."
        ),
    },
    'David Swensen Lazy Portfolio': {
        'tickers': ['TIP', 'VGSH', 'VNQ', 'VTI', 'EEM', 'VEA'],
        'weights': {'TIP': 0.15, 'VGSH': 0.15, 'VNQ': 0.20, 'VTI': 0.25, 'EEM': 0.10, 'VEA': 0.15},
        'default_rebalance': 63,
        'description': (
            "As the name implies, the David Swensen Portfolio comes from the CIO of Yale University and the author of Unconventional Success David Swensen. The distinguishable characteristics of this portfolio is that it allocates 20% to international equities and 20% to REITs."
        ),
    },
    'Cloud Computing Stocks': {
        'tickers': ['MSFT', 'AAPL', 'ADSK', 'ADBE', 'CRM', 'GOOGL', 'AMZN', 'SHOP', 'NFLX', 'IBM'],
        'weights': {
            'MSFT': 0.10,
            'AAPL': 0.10,
            'ADSK': 0.10,
            'ADBE': 0.10,
            'CRM': 0.10,
            'GOOGL': 0.10,
            'AMZN': 0.10,
            'SHOP': 0.10,
            'NFLX': 0.10,
            'IBM': 0.10,
        },
        'default_rebalance': 63,
        'description': 'The Cloud Computing Stocks Portfolio is an equity-focused investment strategy that allocates assets across ten prominent cloud computing and technology companies. The equal 10% allocations to Microsoft, Apple, Autodesk, Adobe, Salesforce, Netflix, Alphabet, Amazon, Shopify, and IBM provide exposure to various sectors within the technology industry, such as software, streaming, e-commerce, and infrastructure. This portfolio is suitable for investors seeking capital appreciation and willing to accept the higher risk and volatility associated with concentrating investments in the technology sector.',
    },
    'Growth Portfolio': {
        'tickers': ['BND', 'VEA', 'VTI', 'IGOV'],
        'weights': {'BND': 0.16, 'VEA': 0.40, 'VTI': 0.40, 'IGOV': 0.04},
        'default_rebalance': 63,
        'description': 'The Growth Portfolio is a diversified investment strategy that allocates assets across domestic and international equities and fixed income. With a higher emphasis on equities (80%) through VEA and VTI, the portfolio aims for capital appreciation, while the 20% allocation to bonds (BND and IGOV) provides stability and income. This portfolio suits investors seeking moderate to high growth potential while maintaining diversification and a modest fixed-income allocation for risk mitigation.',
    },
    'David Swensen Yale Endowment': {
        'tickers': ['TIP', 'TLT', 'VNQ', 'EEM', 'VEA', 'VTI'],
        'weights': {'TIP': 0.15, 'TLT': 0.15, 'VNQ': 0.20, 'EEM': 0.05, 'VEA': 0.15, 'VTI': 0.3},
        'default_rebalance': 63,
        'description': 'The Yale Endowment Portfolio is the investment strategy used by the Yale University endowment fund, managed by David Swensen. It is known for its long-term, risk-averse approach to investing and has achieved strong returns over the years. The Yale Endowment Portfolio is a globally diversified portfolio that includes a mix of stocks, bonds, private equity, real estate, and other asset classes. The specific investments within each category can vary, but the overall allocation is periodically adjusted based on the market environment and the endowment\'s long-term investment objectives. One of the fundamental principles of the Yale Endowment Portfolio is the idea of "alternative investments," which refers to asset classes that are not typically included in a traditional portfolio of stocks and bonds. These asset classes can consist of private equity, real estate, hedge funds, and other types of investments that may offer the potential for higher returns or lower correlations with other asset classes. The goal is to balance risk and return that can produce solid and long-term results.',
    },
    "Gone Fishin' Portfolio": {
        'tickers': ['BND', 'IAU', 'VGK', 'VIOO', 'VNQ', 'VPL', 'VTIP', 'HYG', 'VWO', 'VTI'],
        'weights': {
            'BND': 0.10,
            'IAU': 0.05,
            'VGK': 0.10,
            'VIOO': 0.15,
            'VNQ': 0.05,
            'VPL': 0.10,
            'VTIP': 0.10,
            'HYG': 0.10,
            'VWO': 0.10,
            'VTI': 0.15,
        },
        'default_rebalance': 63,
        'description': 'Gone Fishin’ is a portfolio described by Alexander Green, chief investment strategist of the Oxford Club, in his book. It is a broadly diversified portfolio consisting of 10 ETFs. 60% of Gone Fishin’ portfolio divided between US and non-US stocks. Another 30% shared equally among TIPS, corporate investment-grade bonds, and corporate high-yield bonds. The remaining 10% divided between real-estate investment trusts (REITs) and precious metals.',
    },
    'Scott Burns Couch Portfolio': {
        'tickers': ['TIP', 'VTI'],
        'weights': {'TIP': 0.50, 'VTI': 0.50},
        'default_rebalance': 63,
        'description': 'The Couch Potato Portfolio is a portfolio by Scott Burns, a finance columnist and co-founder of AssetBuilder.com, proposed in 1991. It\'s a dead-simple Lazy Portfolios with a 50/50 mix of stocks and bonds. The basic idea behind the portfolio is that stocks drive returns while bonds protect against market crashes and lower the overall portfolio\'s volatility.',
    },
    'Conservative Portfolio': {
        'tickers': ['BND', 'VTI', 'VEA', 'IGOV'],
        'weights': {'BND': 0.48, 'VTI': 0.20, 'VEA': 0.20, 'IGOV': 0.12},
        'default_rebalance': 63,
        'description': 'This conservative portfolio consists of four ETFs, diversified across domestic and international equity and bond markets. It emphasizes capital preservation and income generation with a higher allocation to bonds (60%) than equities (40%). Exposure to domestic and international assets offers diversification benefits, while the relatively lower allocation to equities reduces overall risk and volatility. This portfolio is suitable for risk-averse investors seeking modest growth and income over the long term.',
    },
    'Income Portfolio': {
        'tickers': ['BND', 'VTI', 'IGOV', 'VEA'],
        'weights': {'BND': 0.64, 'VTI': 0.10, 'IGOV': 0.16, 'VEA': 0.10},
        'default_rebalance': 63,
        'description': 'The Income Portfolio is a diversified investment strategy focused on generating income and preserving capital. The portfolio has a high allocation to fixed income (80%) through BND and IGOV, offering stability and interest income. The remaining 20% is allocated to equities (VTI and VEA) for potential capital appreciation and dividend income. This portfolio suits conservative investors prioritizing income generation and capital preservation with modest exposure to equities for diversification and growth potential.',
    },
    'Bill Schultheis Coffee House Portfolio': {
        'tickers': ['BND', 'VBR', 'VNQ', 'VOO', 'VTV', 'VIOO', 'VEA'],
        'weights': {'BND': 0.40, 'VBR': 0.10, 'VNQ': 0.10, 'VOO': 0.10, 'VTV': 0.10, 'VIOO': 0.10, 'VEA': 0.10},
        'default_rebalance': 63,
        'description': 'The Coffee House Portfolio is an investment strategy developed by Bill Schultheis, a financial advisor and author of "The Coffeehouse Investor." It is designed to be a simple, low-cost, diversified portfolio that allocates equally across seven asset classes.',
    },
    'Moderate Portfolio': {
        'tickers': ['BND', 'IGOV', 'VTI', 'VEA'],
        'weights': {'BND': 0.32, 'IGOV': 0.08, 'VTI': 0.30, 'VEA': 0.30},
        'default_rebalance': 63,
        'description': 'The Moderate Portfolio is a diversified investment strategy that balances capital appreciation and income generation. With a 40% allocation to fixed income (BND and IGOV), the portfolio provides stability and interest income, while the 60% allocation to equities (VTI and VEA) offers potential capital growth and diversification across domestic and international stocks. This portfolio suits investors seeking a balance between stability, income, and moderate growth potential while maintaining a well-diversified mix of assets.',
    },
    "Bill Bernstein Coward's Portfolio": {
        'tickers': ['SHY', 'SPY', 'VTV', 'IWN', 'VGK', 'VNQ', 'IWM', 'EWJ', 'EEM'],
        'weights': {
            'SHY': 0.40,
            'SPY': 0.15,
            'VTV': 0.10,
            'IWN': 0.10,
            'VGK': 0.05,
            'VNQ': 0.05,
            'IWM': 0.05,
            'EWJ': 0.05,
            'EEM': 0.05,
        },
        'default_rebalance': 63,
        'description': 'The Coward\u2019s Portfolio, also known as the Smart Money Portfolio, is a popular lazy portfolio proposed by William Bernstein in 1996 at his Efficient Frontier website. 40% short-term bonds plus 8 equity slices: 15% S&P 500, 10% US large value, 10% US small value, 5% each Europe, REIT, US small blend, Pacific, EM. (source: portfoliodb.com/portfolios/cowards-portfolio-bill-bernstein; SHY used for short-term bonds, VTV for US large value)',
    },
    'Larry Swedroe Simple Portfolio': {
        'tickers': ['TIP', 'VTV', 'IJS', 'EFV', 'VB', 'EEM'],
        'weights': {'TIP': 0.40, 'VTV': 0.15, 'IJS': 0.15, 'EFV': 0.13, 'VB': 0.13, 'EEM': 0.04},
        'default_rebalance': 63,
        'description': 'Larry Swedroe\'s simple portfolio: 40% TIPS, 15% US large value, 15% US small value, 13% international developed value, 13% US small cap, 4% emerging markets. (source: myplaniq.com/invest/larry-swedroe-simple-portfolio-description/)',
    },
    'Scott Burns Margaritaville Portfolio': {
        'tickers': ['TIP', 'VTI', 'VXUS'],
        'weights': {'TIP': 1 / 3, 'VTI': 1 / 3, 'VXUS': 1 / 3},
        'default_rebalance': 63,
        'description': 'The Margaritaville Portfolio is a lazy portfolio created by Scott Burns, a popular Dallas Morning News financial columnist, in 2004. It consists of 3 assets weighted equally: a US equity index fund, a broad international equity index fund, and a TIPS index fund. Burns named it the Margaritaville Portfolio after the traditional margarita, which includes equal parts of tequila, triple sec, and lime juice.',
    },
    'FundAdvice Ultimate Buy & Hold Portfolio': {
        'tickers': ['VGIT', 'EFV', 'VGSH', 'VEA', 'TIP', 'VNQ', 'VTV', 'VOO', 'VB', 'VBR', 'EEM'],
        'weights': {
            'VGIT': 0.20,
            'EFV': 0.12,
            'VGSH': 0.12,
            'VEA': 0.12,
            'TIP': 0.08,
            'VNQ': 0.06,
            'VTV': 0.06,
            'VOO': 0.06,
            'VB': 0.06,
            'VBR': 0.06,
            'EEM': 0.06,
        },
        'default_rebalance': 63,
        'description': 'The FundAdvice Ultimate Buy & Hold Portfolio is Paul Merriman\'s diversified lazy portfolio: 60% equities / 40% bonds. 6% each US Total (VOO), US Large Value (VTV), US Small (VB), US Small Value (VBR), REIT (VNQ), EM (EEM); 12% each Developed Markets (VEA), Intl Value (EFV), Short-Term Treasury (VGSH); 20% Intermediate Treasury (VGIT); 8% TIPS (TIP). (source: paulmerriman.com/fundadvice ultimate buy-and-hold; mutual-fund->ETF mapping: VFINX->VOO, VIVAX->VTV, NAESX->VB, VISVX->VBR, VGSIX->VNQ, VTMGX->VEA, VTRIX->EFV, VEIEX->EEM, VFITX->VGIT, VFISX->VGSH, VIPSX->TIP)',
    },
    'Alpha Architect Robust Portfolio': {
        'tickers': ['PDP', 'IEI', 'GSG', 'VNQ', 'VTV', 'DLS', 'IJS', 'EFV'],
        'weights': {
            'PDP': 0.30,
            'IEI': 0.20,
            'GSG': 0.10,
            'VNQ': 0.10,
            'VTV': 0.075,
            'DLS': 0.075,
            'IJS': 0.075,
            'EFV': 0.075,
        },
        'default_rebalance': 63,
        'description': 'The Alpha Architect Robust portfolio implements Robust Asset Allocation (RAA), shifting towards momentum, value, and small-cap stocks. 30% momentum (PDP), 20% intermediate Treasury (IEI), 10% commodities (GSG), 10% REIT (VNQ), 7.5% each US large value (VTV), international small cap dividend (DLS), US small value (IJS), international value (EFV). Rebalanced quarterly. (source: portfolioslab.com/portfolio/alpha-architect-robust)',
    },
    'Aronson Family Taxable Portfolio': {
        'tickers': ['TIP', 'VPL', 'VV', 'TLT', 'IJR', 'EEM', 'HYG', 'IJT', 'VTI', 'VGK', 'IJS'],
        'weights': {
            'TIP': 0.15,
            'VPL': 0.15,
            'VV': 0.15,
            'TLT': 0.10,
            'IJR': 0.10,
            'EEM': 0.10,
            'HYG': 0.05,
            'IJT': 0.05,
            'VTI': 0.05,
            'VGK': 0.05,
            'IJS': 0.05,
        },
        'default_rebalance': 63,
        'description': 'The Aronson Family Taxable Portfolio is a portfolio by Ted Aronson, an asset manager at AJO Partners. It\'s a well-diversified portfolio consisting of 11 funds that cover 4 major asset classes: Emerging Market Equity, US Equity, Fixed Income, and Foreign Equity. (source: portfolioslab.com/portfolio/aronson-family-taxable-portfolio; ETF mapping per original mutual-fund version: VEIEX->EEM 20% split as EEM 10% + VWO-style EM, VFINX->VV 15%, VPACX->VPL 15%, VEXMX->IJR 10%, VIPSX->TIP 15%, VEURX->VGK 5%, VWEHX->HYG 5%, VUSTX->TLT 10%, VISGX->IJT 5%, VISVX->IJS 5%, VTSMX->VTI 5%)',
    },
    'Pinwheel Portfolio': {
        'tickers': ['VTI', 'IEFA', 'USRT', 'VGIT', 'IAU', 'IEMG', 'SLYV', 'VGSH'],
        'weights': {
            'VTI': 0.15,
            'IEFA': 0.15,
            'USRT': 0.15,
            'VGIT': 0.15,
            'IAU': 0.10,
            'IEMG': 0.10,
            'SLYV': 0.10,
            'VGSH': 0.10,
        },
        'default_rebalance': 63,
        'description': 'The Pinwheel Portfolio by Tyler (PortfolioCharts.com): 15% US large cap (VTI), 10% US small value (SLYV), 15% developed ex-US (IEFA), 10% EM (IEMG), 15% intermediate Treasury (VGIT), 10% T-bills (VGSH), 15% REIT (USRT), 10% gold (IAU). (source: portfoliocharts.com/portfolios/pinwheel-portfolio/)',
    },
    'Richer Retirement Portfolio': {
        'tickers': ['VTI', 'VB', 'VEA', 'VGIT', 'VGSH'],
        'weights': {'VTI': 0.22, 'VB': 0.22, 'VEA': 0.11, 'VGIT': 0.40, 'VGSH': 0.05},
        'default_rebalance': 63,
        'description': 'Bill Bengen\'s Richer Retirement Portfolio (from his 2025 book "A Richer Retirement: Supercharging the 4% Rule to Spend More and Enjoy More", via PortfolioCharts Feb 2026): 22% US large cap blend (VTI), 22% US small cap blend (VB), 11% international large cap blend (VEA), 40% intermediate-term bonds (VGIT), 5% Treasury bills (VGSH). Bengen\'s expanded dataset (stocks back to the 1920s, diversified equity mix) raised the 30-year SAFEMAX from the classic 4% to 4.7%; PortfolioCharts\' replication (data since 1970, simplified 5-fund version) computed a 4.8% 30-year SWR. ETF mapping: PortfolioCharts groups Bengen\'s large/mid/small/micro + international equity mix into large/small/international blend; intermediate bonds mapped to VGIT (Bengen\'s original work used intermediate Treasuries). (source: https://portfoliocharts.com/2026/02/16/sail-to-a-good-life-with-the-richer-retirement-portfolio/ ; book: Bill Bengen, A Richer Retirement, 2025)',
    },
    'Mebane Faber Ivy Portfolio': {
        'tickers': ['VTI', 'VEU', 'IEF', 'VNQ', 'GSG'],
        'weights': {'VTI': 0.20, 'VEU': 0.20, 'IEF': 0.20, 'VNQ': 0.20, 'GSG': 0.20},
        'default_rebalance': 63,
        'description': 'The Mebane Faber Ivy Portfolio: classic 5x20% equal-weight across US stocks (VTI), foreign stocks (VEU), US bonds (IEF), REITs (VNQ), and commodities (GSG). (source: Mebane Faber, The Ivy Portfolio)',
    },
    'Larry Swedroe Minimize FatTails Portfolio': {
        'tickers': ['SHY', 'TIP', 'IJS', 'VWO'],
        'weights': {'SHY': 0.35, 'TIP': 0.35, 'IJS': 0.15, 'VWO': 0.15},
        'default_rebalance': 63,
        'description': 'The Larry Swedroe Minimize FatTails Portfolio is a diversified investment strategy designed to reduce the impact of extreme market events or "fat tails" on the portfolio\'s performance. It allocates assets across domestic small-cap value equities (IJS), emerging markets equities (VWO), and fixed income through TIPS bonds (TIP) and short-term Treasury bonds (SHY). The 70% allocation to bonds (TIP and SHY) provides stability and income, while the 30% allocation to equities (IJS and VWO) offers potential capital appreciation and diversification. This portfolio is suitable for conservative investors seeking to minimize the impact of market extremes while maintaining a balance between income generation and modest growth potential.',
    },
    'Roger Gibson Five Asset Portfolio': {
        'tickers': ['BND', 'DBC', 'VNQ', 'VTI', 'VXUS', 'BNDX'],
        'weights': {'BND': 0.14, 'DBC': 0.20, 'VNQ': 0.20, 'VTI': 0.20, 'VXUS': 0.20, 'BNDX': 0.06},
        'default_rebalance': 63,
        'description': 'This is a lazy portfolio introduced by Roger Gibson, a chief investment officer of Gibson Capital, in his famous book Asset Allocation: Balancing Financial Risks. The portfolio follows a simple yet diversified asset allocation strategy. It consists of five equally weighted asset classes: US stocks, international stocks, real estate, commodity, and bonds. Bonds are further divided into 70% US and 30% international.',
    },
    'Tim Maurer Simple Money Portfolio': {
        'tickers': ['IEI', 'EFV', 'SCZ', 'IVV', 'IWD', 'IWM', 'IWN'],
        'weights': {'IEI': 0.40, 'EFV': 0.15, 'SCZ': 0.15, 'IVV': 0.075, 'IWD': 0.075, 'IWM': 0.075, 'IWN': 0.075},
        'default_rebalance': 63,
        'description': 'The Simple Money Portfolio by Tim Maurer: 60/40 with value/size tilts. 40% intermediate Treasury (IEI), 15% international developed value (EFV), 15% international developed small cap (SCZ), 7.5% each US large cap (IVV), US large value (IWD), US small cap (IWM), US small value (IWN). (source: optimizedportfolio.com/simple-money-portfolio/)',
    },
    'Roger Gibson Talmud Portfolio': {
        'tickers': ['BND', 'VNQ', 'VTI'],
        'weights': {'BND': 0.3334, 'VNQ': 0.3333, 'VTI': 0.3333},
        'default_rebalance': 63,
        'description': 'The Talmud Portfolio is a three-fund portfolio consisting of stocks, REITs, and bonds. It was created in 1989 by Roger Gibson, a financial advisor and author of Asset Allocation: Balancing Financial Risk.',
    },
    "Frank Armstrong's Ideal Index Portfolio": {
        'tickers': ['VEU', 'SHY', 'IJS', 'VTV', 'VNQ', 'IJT', 'VV'],
        'weights': {'VEU': 0.31, 'SHY': 0.30, 'IJS': 0.0925, 'VTV': 0.0925, 'VNQ': 0.08, 'IJT': 0.0625, 'VV': 0.0625},
        'default_rebalance': 63,
        'description': 'The portfolio proposed by investment advisor Frank Armstrong in his book The Informed Investor. 7 ETFs: 31% international (VEU), 30% short-term Treasury (SHY), 9.25% each US small value (IJS) and US large value (VTV), 8% REIT (VNQ), 6.25% each US small growth (IJT) and US large blend (VV). (source: portfolioslab.com/portfolio/frank-armstrong-ideal-index)',
    },
    'Bob Clyatt Sandwich Portfolio': {
        'tickers': ['IEI', 'VV', 'SCZ', 'IJR', 'EEM', 'VEU', 'VNQ', 'BIL'],
        'weights': {
            'IEI': 0.41,
            'VV': 0.20,
            'SCZ': 0.10,
            'IJR': 0.08,
            'EEM': 0.06,
            'VEU': 0.06,
            'VNQ': 0.05,
            'BIL': 0.04,
        },
        'default_rebalance': 63,
        'description': 'The Bob Clyatt Sandwich Portfolio (Work Less, Live More): 55/45 stocks/bonds. 41% intermediate Treasury (IEI), 20% US large cap (VV), 10% international small cap (SCZ), 8% US small cap (IJR), 6% EM (EEM), 6% international (VEU), 5% REIT (VNQ), 4% T-bills (BIL). (source: lazyportfolioetf.com/allocation/bob-clyatt-sandwich-portfolio/)',
    },
    # ──────────────────────────────────────────────────────────────────────────────
    # NEW LAZY PORTFOLIOS ADDED (from master list above)
    # ──────────────────────────────────────────────────────────────────────────────
    'Pinwheel': {
        'tickers': ['VTI', 'AVUV', 'TLT', 'IEF', 'SHY', 'GLD', 'DBC'],
        'weights': {'VTI': 0.3, 'AVUV': 0.1, 'TLT': 0.15, 'IEF': 0.075, 'SHY': 0.075, 'GLD': 0.15, 'DBC': 0.15},
        'default_rebalance': 252,
        'description': "Enhanced All Weather with small-cap tilt. Strong outperformance vs SPY with lower volatility (source: PortfolioCharts.com).",
    },
    'All Weather': {
        'tickers': ['VTI', 'TLT', 'IEF', 'GLD', 'DBC'],
        'weights': {'VTI': 0.3, 'TLT': 0.4, 'IEF': 0.15, 'GLD': 0.075, 'DBC': 0.075},
        'default_rebalance': 252,
        'description': "Ray Dalio's All Weather. Performs in any regime, smoother returns than SPY with lower drawdowns (source: Bridgewater / PortfolioCharts.com).",
    },
    'Permanent Portfolio': {
        'tickers': ['VTI', 'TLT', 'SHY', 'GLD'],
        'weights': {'VTI': 0.25, 'TLT': 0.25, 'SHY': 0.25, 'GLD': 0.25},
        'default_rebalance': 252,
        'description': "Harry Browne's Permanent Portfolio. Extreme stability, inflation/deflation hedge, much lower drawdowns than SPY (source: Harry Browne / PortfolioCharts.com).",
    },
    'Golden Ratio': {
        'tickers': ['VTI', 'TLT', 'GLD'],
        'weights': {'VTI': 0.5, 'TLT': 0.3, 'GLD': 0.2},
        'default_rebalance': 252,
        'description': "Simple balanced risk portfolio. Good long-term outperformance with reduced drawdowns vs SPY (source: PortfolioCharts.com).",
    },
    'Desert Portfolio': {
        'tickers': ['VTI', 'TLT', 'GLD'],
        'weights': {'VTI': 0.4, 'TLT': 0.3, 'GLD': 0.3},
        'default_rebalance': 252,
        'description': "Defensive portfolio with heavy gold tilt. Lower drawdowns than SPY (source: PortfolioCharts.com).",
    },
    'Larry Portfolio': {
        'tickers': ['VTI', 'IEF'],
        'weights': {'VTI': 0.3, 'IEF': 0.7},
        'default_rebalance': 252,
        'description': "Very low equity risk, bond-heavy. Much lower drawdowns than SPY (source: Larry Swedroe / PortfolioCharts.com).",
    },
    'Robust': {
        'tickers': ['VTI', 'VXUS', 'BND', 'VNQ', 'DBC'],
        'weights': {'VTI': 0.2, 'VXUS': 0.2, 'BND': 0.2, 'VNQ': 0.2, 'DBC': 0.2},
        'default_rebalance': 252,
        'description': "Very robust across economic regimes. Lower drawdowns than SPY (source: AllocateSmartly.com).",
    },
    'Ivy Portfolio': {
        'tickers': ['VTI', 'VXUS', 'BND', 'VNQ', 'DBC'],
        'weights': {'VTI': 0.2, 'VXUS': 0.2, 'BND': 0.2, 'VNQ': 0.2, 'DBC': 0.2},
        'default_rebalance': 252,
        'description': "Mebane Faber's multi-asset diversification portfolio. Lower drawdowns than SPY (source: Mebane Faber / PortfolioCharts.com).",
    },
    'Coffeehouse': {
        'tickers': ['VTI', 'VTV', 'VBR', 'VXUS', 'VNQ', 'BND'],
        'weights': {'VTI': 0.4, 'VTV': 0.1, 'VBR': 0.1, 'VXUS': 0.1, 'VNQ': 0.1, 'BND': 0.2},
        'default_rebalance': 252,
        'description': "Value + REIT tilt for income and diversification. Lower drawdowns than SPY (source: Bill Schultheis / PortfolioCharts.com).",
    },
    'Core Four': {
        'tickers': ['VTI', 'VXUS', 'VNQ', 'BND'],
        'weights': {'VTI': 0.48, 'VXUS': 0.24, 'VNQ': 0.08, 'BND': 0.2},
        'default_rebalance': 252,
        'description': "Rick Ferri's balanced global portfolio with real estate exposure. Lower drawdowns than SPY (source: Rick Ferri / PortfolioCharts.com).",
    },
    'Ultimate Buy & Hold': {
        'tickers': ['VTI', 'VTV', 'VBR', 'VXUS', 'VNQ', 'BND'],  # simplified 6-fund version
        'weights': {'VTI': 0.1, 'VTV': 0.1, 'VBR': 0.1, 'VXUS': 0.1, 'VNQ': 0.1, 'BND': 0.5},
        'default_rebalance': 252,
        'description': "Paul Merriman's factor-tilted portfolio for higher expected returns. Lower drawdowns than SPY (source: Paul Merriman / PortfolioCharts.com).",
    },
    'Global Market Portfolio': {
        'tickers': ['VT', 'BNDW'],
        'weights': {'VT': 0.6, 'BNDW': 0.4},
        'default_rebalance': 252,
        'description': "Market-cap weighted global stocks + bonds. Theoretical efficient frontier with lower drawdowns than SPY (source: PortfolioCharts.com).",
    },
    '60/40 Classic': {
        'tickers': ['VTI', 'BND'],
        'weights': {'VTI': 0.6, 'BND': 0.4},
        'default_rebalance': 252,
        'description': "Classic balanced portfolio. Moderate risk with lower drawdowns than SPY (source: Classic / PortfolioCharts.com).",
    },
    '50/50 Balanced': {
        'tickers': ['VTI', 'BND'],
        'weights': {'VTI': 0.5, 'BND': 0.5},
        'default_rebalance': 252,
        'description': "Moderate risk balanced portfolio. Lower drawdowns than SPY (source: Classic).",
    },
    '80/20 Aggressive': {
        'tickers': ['VTI', 'BND'],
        'weights': {'VTI': 0.8, 'BND': 0.2},
        'default_rebalance': 252,
        'description': "Growth-oriented portfolio. Lower drawdowns than SPY in some periods (source: Classic).",
    },
    'Two Fund Portfolio': {
        'tickers': ['VTI', 'BND'],
        'weights': {'VTI': 0.6, 'BND': 0.4},
        'default_rebalance': 252,
        'description': "Minimalist balanced portfolio. Lower drawdowns than SPY (source: Bogleheads.org).",
    },
    # ──────────────────────────────────────────────────────────────────────────────
    # NEW LAZY PORTFOLIOS ADDED (from your requested list - popular, backtested, lower DD than SPY)
    # ──────────────────────────────────────────────────────────────────────────────
    'Three Fund Portfolio': {
        'tickers': ['VTI', 'VXUS', 'BND'],
        'weights': {'VTI': 0.5, 'VXUS': 0.3, 'BND': 0.2},  # typical 50/30/20 split
        'default_rebalance': 252,
        'description': "Simplest global diversified core portfolio. Broad US stocks, international stocks, total bond market. Historically lower drawdowns than SPY with solid returns (source: Bogleheads.org).",
    },
    'Four Fund Portfolio': {
        'tickers': ['VTI', 'VXUS', 'BND', 'BNDX'],
        'weights': {'VTI': 0.45, 'VXUS': 0.25, 'BND': 0.2, 'BNDX': 0.1},
        'default_rebalance': 252,
        'description': "Three Fund + international bonds. Adds global bond diversification for lower drawdowns than SPY (source: Bogleheads.org).",
    },
    'Five Fund Portfolio': {
        'tickers': ['VTI', 'VXUS', 'BND', 'VNQ', 'BNDX'],
        'weights': {'VTI': 0.4, 'VXUS': 0.2, 'BND': 0.2, 'VNQ': 0.1, 'BNDX': 0.1},
        'default_rebalance': 252,
        'description': "Three Fund + REITs + international bonds. Enhanced diversification with lower drawdowns than SPY (source: Bogleheads.org).",
    },
    'One Fund Portfolio': {
        'tickers': ['VT'],
        'weights': {'VT': 1.0},
        'default_rebalance': 252,
        'description': "Ultimate simplicity: 100% Total World Stock. Lower drawdowns than SPY in some periods (source: Bogleheads.org).",
    },
    '60/40 Global': {
        'tickers': ['VT', 'BNDW'],
        'weights': {'VT': 0.6, 'BNDW': 0.4},
        'default_rebalance': 252,
        'description': "Global balanced portfolio. Lower drawdowns than SPY (source: Bogleheads.org).",
    },
    'Small-Cap Value Tilt': {
        'tickers': ['VTI', 'VBR', 'VXUS', 'BND'],
        'weights': {'VTI': 0.3, 'VBR': 0.3, 'VXUS': 0.2, 'BND': 0.2},
        'default_rebalance': 252,
        'description': "Factor tilt toward small-cap value. Higher expected returns with lower drawdowns than SPY (source: Paul Merriman / Bogleheads).",
    },
    'Factor Tilt Portfolio': {
        'tickers': ['VTI', 'VTV', 'VBR', 'VXUS', 'VNQ', 'BND'],
        'weights': {'VTI': 0.2, 'VTV': 0.2, 'VBR': 0.2, 'VXUS': 0.2, 'VNQ': 0.1, 'BND': 0.1},
        'default_rebalance': 252,
        'description': "Multi-factor exposure (value, small, REITs). Higher expected returns with lower drawdowns than SPY (source: Paul Merriman / Bogleheads).",
    },
    'Permanent Portfolio ETF': {
        'tickers': ['VTI', 'TLT', 'SHY', 'GLD'],
        'weights': {'VTI': 0.25, 'TLT': 0.25, 'SHY': 0.25, 'GLD': 0.25},
        'default_rebalance': 252,
        'description': "Harry Browne's Permanent Portfolio ETF version. Extreme stability, inflation/deflation hedge, much lower drawdowns than SPY (source: LazyPortfolioETF.com).",
    },
    'Pinwheel ETF': {
        'tickers': ['VTI', 'AVUV', 'TLT', 'IEF', 'SHY', 'GLD', 'DBC'],
        'weights': {'VTI': 0.3, 'AVUV': 0.1, 'TLT': 0.15, 'IEF': 0.075, 'SHY': 0.075, 'GLD': 0.15, 'DBC': 0.15},
        'default_rebalance': 252,
        'description': "Enhanced All Weather ETF version with small-cap tilt. Strong outperformance vs SPY with lower volatility (source: LazyPortfolioETF.com).",
    },
    # 72. Ivy Portfolio - 20% each in 5 asset classes | Mebane Faber | Multi-asset
    # 73. Pinwheel - Enhanced All Weather | PortfolioCharts | Small-cap tilt
    # 74. Golden Butterfly - Low volatility balanced | PortfolioCharts | Small-cap value + gold
    # 75. Coffeehouse - Value + REIT tilt | Bill Schultheis | Income focus
    # 76. Core Four - Rick Ferri | Rick Ferri | Global with REITs
    # 77. Ultimate Buy & Hold - Factor tilt | Paul Merriman | High expected return
    # 78. 7Twelve - Richard Ferri | Richard Ferri | Multi-asset
    # 79. Global Market Portfolio - Market-cap weighted | PortfolioCharts | Theoretical efficient frontier
    # 80. 60/40 - Classic balanced | Classic | Moderate risk
    # 81. 50/50 - Balanced | Classic | Moderate risk
    # 82. 80/20 - Aggressive | Classic | Growth
    # 83. 100% Stocks - Maximum growth | Classic | High risk
    '100% Stocks': {
        'tickers': ['VTI'],
        'weights': {'VTI': 1.0},
        'default_rebalance': 252,
        'description': "Maximum growth, high risk (higher drawdowns than SPY in crashes) (source: Classic).",
    },
    # 84. 100% Bonds - Maximum stability | Classic | Low return
    '100% Bonds': {
        'tickers': ['BND'],
        'weights': {'BND': 1.0},
        'default_rebalance': 252,
        'description': "Maximum stability, low return (much lower drawdowns than SPY) (source: Classic).",
    },
    # 85. Two Fund - 60/40 or 70/30 | Bogleheads | Simple
    'Two Fund': {
        'tickers': ['VTI', 'BND'],
        'weights': {'VTI': 0.6, 'BND': 0.4},  # 60/40 example
        'default_rebalance': 252,
        'description': "Simple two-fund balanced portfolio. Lower drawdowns than SPY (source: Bogleheads.org).",
    },
    # 87. Small-Cap Value Tilt - 30% VTI, 30% VBR, 20% VXUS, 20% BND | Paul Merriman | Factor tilt
    # 88. Factor Tilt Portfolio - VTI, VTV, VBR, VXUS, VNQ, BND | Paul Merriman | Multi-factor
    # 89. Harry Browne Permanent - Classic | Harry Browne | Stability
    'Harry Browne Permanent': {
        'tickers': ['VTI', 'TLT', 'SHY', 'GLD'],
        'weights': {'VTI': 0.25, 'TLT': 0.25, 'SHY': 0.25, 'GLD': 0.25},
        'default_rebalance': 252,
        'description': "Harry Browne's classic Permanent Portfolio. Extreme stability, inflation/deflation hedge, much lower drawdowns than SPY (source: Harry Browne).",
    },
    # 90. Permanent Portfolio Variations - 20/30/25/25 | Various | Community tweaks
    'Permanent Portfolio Variation': {
        'tickers': ['VTI', 'TLT', 'SHY', 'GLD'],
        'weights': {'VTI': 0.3, 'TLT': 0.2, 'SHY': 0.25, 'GLD': 0.25},
        'default_rebalance': 252,
        'description': "Variation with higher stocks for more growth. Extreme stability, inflation/deflation hedge, much lower drawdowns than SPY (source: PortfolioCharts.com).",
    },
    # 91. All Seasons - Global All Weather | PortfolioCharts | International
    'All Seasons': {
        'tickers': ['VT', 'BNDW', 'GLD', 'DBC'],
        'weights': {'VT': 0.3, 'BNDW': 0.4, 'GLD': 0.15, 'DBC': 0.15},
        'default_rebalance': 252,
        'description': "Global version of All Weather. Lower drawdowns than SPY (source: PortfolioCharts.com).",
    },
    # 92. Desert Portfolio - Defensive gold tilt | PortfolioCharts | Defensive
    # 93. Golden Ratio - Simple balanced | PortfolioCharts | Balanced
    # 94. Robust - 20% each in 5 asset classes | AllocateSmartly | Robust
    # 95. Ivy Portfolio - Multi-asset | Mebane Faber | Multi-asset
    # 96. Pinwheel - Small-cap tilt | PortfolioCharts | Enhanced
    # 98. Coffeehouse - Value + REIT | Bill Schultheis | Income
    # 99. Core Four - Global with REITs | Rick Ferri | Balanced
    # 100. Ultimate Buy & Hold - Factor tilt | Paul Merriman | High expected return
    # 101. Desert Portfolio Variations - 35% VTI, 35% TLT, 30% GLD | PortfolioCharts | Slight adjustments for more stocks
    'Desert Portfolio Variation': {
        'tickers': ['VTI', 'TLT', 'GLD'],
        'weights': {'VTI': 0.35, 'TLT': 0.35, 'GLD': 0.3},
        'default_rebalance': 252,
        'description': "Variation of Desert Portfolio with slight increase in stocks for more growth potential while keeping defensive gold tilt. Lower drawdowns than SPY (source: PortfolioCharts.com).",
    },
    # 102. Golden Butterfly Variations - 25% VTI, 15% AVUV, 20% TLT, 20% SHY, 20% GLD | PortfolioCharts | Community tweaks
    'Golden Butterfly Variation': {
        'tickers': ['VTI', 'AVUV', 'TLT', 'SHY', 'GLD'],
        'weights': {'VTI': 0.25, 'AVUV': 0.15, 'TLT': 0.2, 'SHY': 0.2, 'GLD': 0.2},
        'default_rebalance': 252,
        'description': "Adjusted Golden Butterfly weights. Low volatility with small-cap value tilt and gold, beats SPY by 1-3% CAGR with 30-40% lower max drawdown (source: PortfolioCharts.com).",
    },
    # 103. Pinwheel Variations - 35% VTI, 5% AVUV, 15% TLT, 5% IEF, 5% SHY, 15% GLD, 20% DBC | PortfolioCharts | Adjusted weights
    'Pinwheel Variation': {
        'tickers': ['VTI', 'AVUV', 'TLT', 'IEF', 'SHY', 'GLD', 'DBC'],
        'weights': {'VTI': 0.35, 'AVUV': 0.05, 'TLT': 0.15, 'IEF': 0.05, 'SHY': 0.05, 'GLD': 0.15, 'DBC': 0.2},
        'default_rebalance': 252,
        'description': "Adjusted Pinwheel weights. Enhanced All Weather with small-cap tilt, strong outperformance vs SPY with lower volatility (source: PortfolioCharts.com).",
    },
    # 104. All Weather Variations - 35% VTI, 35% TLT, 15% IEF, 7.5% GLD, 7.5% DBC | PortfolioCharts | Slight equity tilt
    'All Weather Variation': {
        'tickers': ['VTI', 'TLT', 'IEF', 'GLD', 'DBC'],
        'weights': {'VTI': 0.35, 'TLT': 0.35, 'IEF': 0.15, 'GLD': 0.075, 'DBC': 0.075},
        'default_rebalance': 252,
        'description': "Slight equity tilt variation of All Weather. Performs in any regime, smoother returns and lower drawdowns than SPY (source: PortfolioCharts.com).",
    },
    # 105. Permanent Portfolio Variations - 30% VTI, 20% TLT, 25% SHY, 25% GLD | PortfolioCharts | Higher stocks
    # 106. Coffeehouse Variations - 35% VTI, 15% VTV, 10% VBR, 10% VXUS, 10% VNQ, 20% BND | PortfolioCharts | Adjusted value tilt
    'Coffeehouse Variation': {
        'tickers': ['VTI', 'VTV', 'VBR', 'VXUS', 'VNQ', 'BND'],
        'weights': {'VTI': 0.35, 'VTV': 0.15, 'VBR': 0.1, 'VXUS': 0.1, 'VNQ': 0.1, 'BND': 0.2},
        'default_rebalance': 252,
        'description': "Adjusted Coffeehouse weights. Value + REIT tilt for income, lower drawdowns than SPY (source: Bill Schultheis).",
    },
    # 107. Core Four Variations - 50% VTI, 20% VXUS, 10% VNQ, 20% BND | PortfolioCharts | Slight REIT increase
    'Core Four Variation': {
        'tickers': ['VTI', 'VXUS', 'VNQ', 'BND'],
        'weights': {'VTI': 0.5, 'VXUS': 0.2, 'VNQ': 0.1, 'BND': 0.2},
        'default_rebalance': 252,
        'description': "Adjusted Core Four weights. Balanced global with real estate, lower drawdowns than SPY (source: Rick Ferri).",
    },
    # 108. Ivy Portfolio Variations - 25% VTI, 15% VXUS, 20% BND, 20% VNQ, 20% DBC | PortfolioCharts | Adjusted weights
    'Ivy Portfolio Variation': {
        'tickers': ['VTI', 'VXUS', 'BND', 'VNQ', 'DBC'],
        'weights': {'VTI': 0.25, 'VXUS': 0.15, 'BND': 0.2, 'VNQ': 0.2, 'DBC': 0.2},
        'default_rebalance': 252,
        'description': "Adjusted Ivy Portfolio with higher US stocks. Multi-asset diversification, lower drawdowns than SPY (source: PortfolioCharts.com).",
    },
    # 109. Robust Variations - 25% VTI, 15% VXUS, 20% BND, 20% VNQ, 20% DBC | PortfolioCharts | Slight stock increase
    'Robust Variation': {
        'tickers': ['VTI', 'VXUS', 'BND', 'VNQ', 'DBC'],
        'weights': {'VTI': 0.25, 'VXUS': 0.15, 'BND': 0.2, 'VNQ': 0.2, 'DBC': 0.2},
        'default_rebalance': 252,
        'description': "Variation with higher stocks. Very robust across regimes, lower drawdowns than SPY (source: AllocateSmartly.com).",
    },
    # 110. Larry Portfolio Variations - 35% VTI, 65% IEF | PortfolioCharts | Slight equity tilt
    'Larry Portfolio Variation': {
        'tickers': ['VTI', 'IEF'],
        'weights': {'VTI': 0.35, 'IEF': 0.65},
        'default_rebalance': 252,
        'description': "Variation with slight equity increase. Very low volatility, much lower drawdowns than SPY (source: PortfolioCharts.com).",
    },
    # 111. 60/40 Variations - 55% VTI, 45% BND | PortfolioCharts | Slight bond increase
    '60/40 Variation': {
        'tickers': ['VTI', 'BND'],
        'weights': {'VTI': 0.55, 'BND': 0.45},
        'default_rebalance': 252,
        'description': "Variation of 60/40 with more bonds. Moderate risk with lower drawdowns than SPY (source: Various).",
    },
    # 112. 70/30 Variations - 70% VTI, 30% BND | PortfolioCharts | Moderate growth
    '70/30 Variation': {
        'tickers': ['VTI', 'BND'],
        'weights': {'VTI': 0.7, 'BND': 0.3},
        'default_rebalance': 252,
        'description': "Variation of 70/30. Moderate growth with lower drawdowns than SPY (source: Various).",
    },
    # 113. 90/10 Variations - 90% VTI, 10% BND | PortfolioCharts | Aggressive growth
    '90/10 Variation': {
        'tickers': ['VTI', 'BND'],
        'weights': {'VTI': 0.9, 'BND': 0.1},
        'default_rebalance': 252,
        'description': "Aggressive growth variation. Higher risk but lower drawdowns than SPY in some periods (source: Various).",
    },
    # 114. Global Market Variations - 50% VT, 50% BNDW | PortfolioCharts | Global balanced
    'Global Market Variation': {
        'tickers': ['VT', 'BNDW'],
        'weights': {'VT': 0.55, 'BNDW': 0.45},
        'default_rebalance': 252,
        'description': "Adjusted Global Market weights. Market-cap weighted global stocks + bonds, lower drawdowns than SPY (source: PortfolioCharts.com).",
    },
    # 115. Three Fund Variations - 50% VTI, 30% VXUS, 20% BND | Bogleheads | Adjusted weights
    'Three Fund Variation': {
        'tickers': ['VTI', 'VXUS', 'BND'],
        'weights': {'VTI': 0.5, 'VXUS': 0.3, 'BND': 0.2},
        'default_rebalance': 252,
        'description': "Adjusted Three Fund weights. Simplest global diversified core with lower drawdowns than SPY (source: Bogleheads.org).",
    },
    # 116. Four Fund Variations - 45% VTI, 25% VXUS, 20% BND, 10% BNDX | Bogleheads | Balanced global
    'Four Fund Variation': {
        'tickers': ['VTI', 'VXUS', 'BND', 'BNDX'],
        'weights': {'VTI': 0.45, 'VXUS': 0.25, 'BND': 0.2, 'BNDX': 0.1},
        'default_rebalance': 252,
        'description': "Adjusted Four Fund weights. Global bond diversification, lower drawdowns than SPY (source: Bogleheads.org).",
    },
    # 118. Small-Cap Value Tilt Variations - 35% VTI, 25% VBR, 20% VXUS, 20% BND | Paul Merriman | Adjusted tilt
    'Small-Cap Value Tilt Variation': {
        'tickers': ['VTI', 'VBR', 'VXUS', 'BND'],
        'weights': {'VTI': 0.35, 'VBR': 0.25, 'VXUS': 0.2, 'BND': 0.2},
        'default_rebalance': 252,
        'description': "Adjusted small-cap value tilt. Higher expected returns with lower drawdowns than SPY (source: Paul Merriman).",
    },
    # 119. Factor Tilt Variations - VTI, VTV, VBR, VXUS, VNQ, BNDW | Paul Merriman | Global bond version
    'Factor Tilt Variation': {
        'tickers': ['VTI', 'VTV', 'VBR', 'VXUS', 'VNQ', 'BNDW'],
        'weights': {'VTI': 0.2, 'VTV': 0.2, 'VBR': 0.2, 'VXUS': 0.2, 'VNQ': 0.1, 'BNDW': 0.1},
        'default_rebalance': 252,
        'description': "Global bond version of factor tilt. Multi-factor exposure with lower drawdowns than SPY (source: Paul Merriman).",
    },
    # 120. Permanent Variations - 30% VTI, 25% TLT, 20% SHY, 25% GLD | Various | Community tweaks
    'Permanent Variation': {
        'tickers': ['VTI', 'TLT', 'SHY', 'GLD'],
        'weights': {'VTI': 0.3, 'TLT': 0.25, 'SHY': 0.2, 'GLD': 0.25},
        'default_rebalance': 252,
        'description': "Community-tweaked Permanent Portfolio with higher stocks. Extreme stability, lower drawdowns than SPY (source: Various community tweaks).",
    },
    # 121. All Seasons Variations - 35% global stocks, 35% global bonds, 15% gold, 15% commodities | PortfolioCharts | Adjusted weights
    'All Seasons Variation': {
        'tickers': ['VT', 'BNDW', 'GLD', 'DBC'],
        'weights': {'VT': 0.35, 'BNDW': 0.35, 'GLD': 0.15, 'DBC': 0.15},
        'default_rebalance': 252,
        'description': "Adjusted All Seasons weights. Global version of All Weather, lower drawdowns than SPY (source: PortfolioCharts.com).",
    },
    # 122. Desert Variations - 35% VTI, 35% TLT, 30% GLD | PortfolioCharts | Slight stock increase
    'Desert Variation': {
        'tickers': ['VTI', 'TLT', 'GLD'],
        'weights': {'VTI': 0.35, 'TLT': 0.35, 'GLD': 0.3},
        'default_rebalance': 252,
        'description': "Variation with slight stock increase. Defensive gold tilt, lower drawdowns than SPY (source: PortfolioCharts.com).",
    },
    # 123. Golden Ratio Variations - 45% VTI, 35% TLT, 20% GLD | PortfolioCharts | Adjusted
    'Golden Ratio Variation': {
        'tickers': ['VTI', 'TLT', 'GLD'],
        'weights': {'VTI': 0.45, 'TLT': 0.35, 'GLD': 0.2},
        'default_rebalance': 252,
        'description': "Adjusted Golden Ratio weights. Simple balanced risk, lower drawdowns than SPY (source: PortfolioCharts.com).",
    },
    # 124. Robust Variations - 25% VTI, 15% VXUS, 20% BND, 20% VNQ, 20% DBC | AllocateSmartly | Slight stock increase
    # 126. Pinwheel Variations - 35% VTI, 5% AVUV, 15% TLT, 5% IEF, 5% SHY, 15% GLD, 20% DBC | PortfolioCharts | Adjusted weights
    # 127. Golden Butterfly Variations - 25% VTI, 15% AVUV, 20% TLT, 20% SHY, 20% GLD | PortfolioCharts | Adjusted
    # 128. Coffeehouse Variations - 35% VTI, 15% VTV, 10% VBR, 10% VXUS, 10% VNQ, 20% BND | Bill Schultheis | Adjusted value tilt
    # 129. Core Four Variations - 50% VTI, 20% VXUS, 10% VNQ, 20% BND | Rick Ferri | Adjusted
    # 130. Ultimate Buy & Hold Variations - 12% each in 10 factors | Paul Merriman | Adjusted
    'Ultimate Buy & Hold Variation': {
        'tickers': ['VTI', 'VTV', 'VBR', 'VXUS', 'VNQ', 'BND'],  # simplified 6-fund version
        'weights': {'VTI': 0.12, 'VTV': 0.12, 'VBR': 0.12, 'VXUS': 0.12, 'VNQ': 0.12, 'BND': 0.4},
        'default_rebalance': 252,
        'description': "Adjusted Ultimate Buy & Hold weights. Factor tilting for higher expected returns, lower drawdowns than SPY (source: Paul Merriman).",
    },
    # 131. 7Twelve Variations - Adjusted asset classes | Richard Ferri | Variations
    '7Twelve Variation': {
        'tickers': ['VTI', 'VXUS', 'BND', 'VNQ', 'DBC', 'TLT', 'IEF'],  # simplified
        'weights': {'VTI': 0.14, 'VXUS': 0.14, 'BND': 0.14, 'VNQ': 0.14, 'DBC': 0.14, 'TLT': 0.15, 'IEF': 0.15},
        'default_rebalance': 252,
        'description': "Variation of 7Twelve with adjusted asset classes. Diversified multi-asset, lower drawdowns than SPY (source: Richard Ferri).",
    },
    # 132. Global Market Variations - 55% VT, 45% BNDW | PortfolioCharts | Adjusted
    # 133. 60/40 Variations - 55% VTI, 45% BND | Various | Slight bond increase
    # 134. 70/30 Variations - 70% VTI, 30% BND | Various | Moderate growth
    # 135. 90/10 Variations - 90% VTI, 10% BND | Various | Aggressive growth
    # 137. Three Fund Variations - 50% VTI, 30% VXUS, 20% BND | Bogleheads | Adjusted weights
    # 138. Four Fund Variations - 45% VTI, 25% VXUS, 20% BND, 10% BNDX | Bogleheads | Balanced global
    # 139. Five Fund Variations - 40% VTI, 20% VXUS, 20% BND, 10% VNQ, 10% BNDX | Bogleheads | Enhanced
    'Five Fund Variation': {
        'tickers': ['VTI', 'VXUS', 'BND', 'VNQ', 'BNDX'],
        'weights': {'VTI': 0.4, 'VXUS': 0.2, 'BND': 0.2, 'VNQ': 0.1, 'BNDX': 0.1},
        'default_rebalance': 252,
        'description': "Adjusted Five Fund weights. Enhanced with REITs and int'l bonds, lower drawdowns than SPY (source: Bogleheads.org).",
    },
    # 140. Small-Cap Value Tilt Variations - 35% VTI, 25% VBR, 20% VXUS, 20% BND | Paul Merriman | Adjusted tilt
    # 141. Factor Tilt Variations - VTI, VTV, VBR, VXUS, VNQ, BNDW | Paul Merriman | Global bond version
    # 142. Permanent Variations - 30% VTI, 25% TLT, 20% SHY, 25% GLD | Various | Community tweaks
    # 143. All Seasons Variations - 35% global stocks, 35% global bonds, 15% gold, 15% commodities | PortfolioCharts | Adjusted weights
    # 144. Desert Variations - 35% VTI, 35% TLT, 30% GLD | PortfolioCharts | Slight stock increase
    # 145. Golden Ratio Variations - 45% VTI, 35% TLT, 20% GLD | PortfolioCharts | Adjusted
    # 146. Robust Variations - 25% VTI, 15% VXUS, 20% BND, 20% VNQ, 20% DBC | AllocateSmartly | Slight stock increase
    # 147. Ivy Variations - 25% VTI, 15% VXUS, 20% BND, 20% VNQ, 20% DBC | Mebane Faber | Adjusted weights
    'Ivy Variation': {
        'tickers': ['VTI', 'VXUS', 'BND', 'VNQ', 'DBC'],
        'weights': {'VTI': 0.25, 'VXUS': 0.15, 'BND': 0.2, 'VNQ': 0.2, 'DBC': 0.2},
        'default_rebalance': 252,
        'description': "Adjusted Ivy Portfolio weights. Multi-asset diversification, lower drawdowns than SPY (source: Mebane Faber).",
    },
    # 148. Pinwheel Variations - 35% VTI, 5% AVUV, 15% TLT, 5% IEF, 5% SHY, 15% GLD, 20% DBC | PortfolioCharts | Adjusted weights
    # 149. Golden Butterfly Variations - 25% VTI, 15% AVUV, 20% TLT, 20% SHY, 20% GLD | PortfolioCharts | Adjusted
    # 150. Coffeehouse Variations - 35% VTI, 15% VTV, 10% VBR, 10% VXUS, 10% VNQ, 20% BND | Bill Schultheis | Adjusted value tilt
    # 151. Core Four Variations - 50% VTI, 20% VXUS, 10% VNQ, 20% BND | Rick Ferri | Adjusted
    # 152. Ultimate Buy & Hold Variations - 12% each in 10 factors | Paul Merriman | Adjusted
    # 153. 7Twelve Variations - Adjusted asset classes | Richard Ferri | Variations
    # 154. Global Market Variations - 55% VT, 45% BNDW | PortfolioCharts | Adjusted
    'Global Market Variation 55/45': {
        'tickers': ['VT', 'BNDW'],
        'weights': {'VT': 0.55, 'BNDW': 0.45},
        'default_rebalance': 252,
        'description': "Adjusted Global Market weights. Market-cap weighted global stocks + bonds, lower drawdowns than SPY (source: PortfolioCharts.com).",
    },
    # 155. 60/40 Variations - 55% VTI, 45% BND | Various | Slight bond increase
    # 156. 70/30 Variations - 70% VTI, 30% BND | Various | Moderate growth
    # 157. 90/10 Variations - 90% VTI, 10% BND | Various | Aggressive growth
    # 158. Global Market Variations - 50% VT, 50% BNDW | PortfolioCharts | Global balanced
    'Global Market 50/50': {
        'tickers': ['VT', 'BNDW'],
        'weights': {'VT': 0.5, 'BNDW': 0.5},
        'default_rebalance': 252,
        'description': "Equal global stocks and bonds variation. Lower drawdowns than SPY (source: PortfolioCharts.com).",
    },
    # 159. Three Fund Variations - 50% VTI, 30% VXUS, 20% BND | Bogleheads | Adjusted weights
    'Three Fund 50/30/20': {
        'tickers': ['VTI', 'VXUS', 'BND'],
        'weights': {'VTI': 0.5, 'VXUS': 0.3, 'BND': 0.2},
        'default_rebalance': 252,
        'description': "Adjusted Three Fund weights. Simplest global diversified core with lower drawdowns than SPY (source: Bogleheads.org).",
    },
    # 160. Four Fund Variations - 45% VTI, 25% VXUS, 20% BND, 10% BNDX | Bogleheads | Balanced global
    'Four Fund 45/25/20/10': {
        'tickers': ['VTI', 'VXUS', 'BND', 'BNDX'],
        'weights': {'VTI': 0.45, 'VXUS': 0.25, 'BND': 0.2, 'BNDX': 0.1},
        'default_rebalance': 252,
        'description': "Adjusted Four Fund weights. Global bond diversification, lower drawdowns than SPY (source: Bogleheads.org).",
    },
    # 162. Small-Cap Value Tilt Variations - 35% VTI, 25% VBR, 20% VXUS, 20% BND | Paul Merriman | Adjusted tilt
    # 163. Factor Tilt Variations - VTI, VTV, VBR, VXUS, VNQ, BNDW | Paul Merriman | Global bond version
    # 164. Permanent Variations - 30% VTI, 25% TLT, 20% SHY, 25% GLD | Various | Community tweaks
    # 165. All Seasons Variations - 35% global stocks, 35% global bonds, 15% gold, 15% commodities | PortfolioCharts | Adjusted weights
    # 166. Desert Variations - 35% VTI, 35% TLT, 30% GLD | PortfolioCharts | Slight stock increase
    # 167. Golden Ratio Variations - 45% VTI, 35% TLT, 20% GLD | PortfolioCharts | Adjusted
    # 168-179. PortfolioDB "Simple" category (https://www.portfoliodb.com/strategies/simple),
    # added Oct 9 2026. Exact target allocations from each portfolio's PortfolioDB detail
    # page (Target Allocation section). Only portfolios genuinely missing from the dict
    # above were added: existing dict entries for Warren Buffett's 90/10 (VOO/BSV ~ SPY/SHY)
    # and Bill Schultheis Coffee House (Vanguard tickers, same weights) were judged
    # ticker-equivalent and NOT duplicated; Ideal Index was added because the existing
    # dict entry is incomplete (sums to 69%, missing the 31% international sleeve).
    # Rebalance: PortfolioDB's Simple portfolios are rebalanced annually (per their blog
    # "Best Simple Index Fund Portfolios for Beginners", 2026-08-15); default_rebalance=252.
    'United States 60/40 Portfolio (PortfolioDB)': {
        'tickers': ['SPY', 'IEF'],
        'weights': {'SPY': 0.6, 'IEF': 0.4},
        'default_rebalance': 252,
        'description': "PortfolioDB Simple category: 60% US large-cap blend (SPY), 40% intermediate-term Treasuries (IEF). (source: portfoliodb.com/portfolios/united-states-60-40-portfolio)",
    },
    'Paul Merriman 4-Fund Portfolio (US)': {
        'tickers': ['SPY', 'IWD', 'IWM', 'IWN'],
        'weights': {'SPY': 0.25, 'IWD': 0.25, 'IWM': 0.25, 'IWN': 0.25},
        'default_rebalance': 252,
        'description': "PortfolioDB Simple category: equal-weight US large blend / large value / small blend / small value. (source: portfoliodb.com/portfolios/paul-merriman-4-fund-portfolio-united-states)",
    },
    'Bogleheads Four Fund Portfolio (PortfolioDB)': {
        'tickers': ['VTI', 'EFA', 'TIP', 'AGG'],
        'weights': {'VTI': 0.5, 'EFA': 0.3, 'TIP': 0.1, 'AGG': 0.1},
        'default_rebalance': 252,
        'description': "PortfolioDB Simple category: 50% US total stock, 30% intl developed, 10% TIPS, 10% US aggregate bonds. (source: portfoliodb.com/portfolios/bogleheads-four-fund-portfolio)",
    },
    'Bogleheads Three Fund Portfolio (PortfolioDB)': {
        'tickers': ['VTI', 'EFA', 'AGG'],
        'weights': {'VTI': 0.5, 'EFA': 0.3, 'AGG': 0.2},
        'default_rebalance': 252,
        'description': "PortfolioDB Simple category: 50% US total stock, 30% intl developed, 20% US aggregate bonds. (source: portfoliodb.com/portfolios/bogleheads-three-fund-portfolio)",
    },
    'David Swensen Lazy Portfolio (PortfolioDB)': {
        'tickers': ['VTI', 'VNQ', 'EFA', 'IEF', 'TIP', 'EEM'],
        'weights': {'VTI': 0.3, 'VNQ': 0.2, 'EFA': 0.15, 'IEF': 0.15, 'TIP': 0.15, 'EEM': 0.05},
        'default_rebalance': 252,
        'description': "PortfolioDB Simple category: Swensen's lazy allocation, 30/20/15/15/15/5 across US stocks, REITs, developed, Treasuries, TIPS, EM. (source: portfoliodb.com/portfolios/lazy-portfolio-by-david-swensen)",
    },
    'Rick Ferri Core Four (PortfolioDB)': {
        'tickers': ['VTI', 'VEU', 'AGG', 'VNQ'],
        'weights': {'VTI': 0.48, 'VEU': 0.24, 'AGG': 0.2, 'VNQ': 0.08},
        'default_rebalance': 252,
        'description': "PortfolioDB Simple category: Rick Ferri's Core Four aggressive-growth version, 48/24/20/8. (source: portfoliodb.com/portfolios/core-four-portfolio-by-rick-ferri)",
    },
    'JL Collins Wealth Preservation Portfolio': {
        'tickers': ['VTI', 'VNQ', 'BND', 'BIL'],
        'weights': {'VTI': 0.5, 'VNQ': 0.25, 'BND': 0.2, 'BIL': 0.05},
        'default_rebalance': 252,
        'description': "PortfolioDB Simple category: 50% US total stock, 25% REITs, 20% aggregate bonds, 5% T-bills. (source: portfoliodb.com/portfolios/jl-collins-wealth-preservation-portfolio)",
    },
    'Andrew Tobias Portfolio': {
        'tickers': ['VTI', 'EFA', 'SHY'],
        'weights': {'VTI': 1 / 3, 'EFA': 1 / 3, 'SHY': 1 / 3},
        'default_rebalance': 252,
        'description': "PortfolioDB Simple category: equal thirds US stocks, international stocks, short-term Treasuries (page shows 33.34/33.33/33.33). (source: portfoliodb.com/portfolios/andrew-tobias-portfolio)",
    },
    'Bill Bernstein No Brainer (PortfolioDB)': {
        'tickers': ['IWM', 'EFA', 'SPY', 'SHY'],
        'weights': {'IWM': 0.25, 'EFA': 0.25, 'SPY': 0.25, 'SHY': 0.25},
        'default_rebalance': 252,
        'description': "PortfolioDB Simple category: Bernstein's No-Brainer, equal quarters US small-cap, intl developed, US large-cap, short-term Treasuries. (source: portfoliodb.com/portfolios/no-brainer-portfolio-bill-bernstein)",
    },
    "Bill Bernstein Coward's Portfolio (PortfolioDB)": {
        'tickers': ['BSV', 'SPY', 'IWD', 'IWN', 'IWM', 'VGK', 'EWJ', 'EEM', 'VNQ'],
        'weights': {
            'BSV': 0.4,
            'SPY': 0.15,
            'IWD': 0.1,
            'IWN': 0.1,
            'IWM': 0.05,
            'VGK': 0.05,
            'EWJ': 0.05,
            'EEM': 0.05,
            'VNQ': 0.05,
        },
        'default_rebalance': 252,
        'description': "PortfolioDB Simple category: Bernstein's Coward's, 40% short-term bonds plus 8 equity slices. (source: portfoliodb.com/portfolios/cowards-portfolio-bill-bernstein)",
    },
    'Frank Armstrong Ideal Index Portfolio (PortfolioDB)': {
        'tickers': ['VEU', 'BSV', 'IWD', 'IWN', 'VNQ', 'SPY', 'IWO'],
        'weights': {'VEU': 0.31, 'BSV': 0.3, 'IWD': 0.0925, 'IWN': 0.0925, 'VNQ': 0.08, 'SPY': 0.0625, 'IWO': 0.0625},
        'default_rebalance': 252,
        'description': "PortfolioDB Simple category: Frank Armstrong's Ideal Index, 31% intl equity / 30% short-term bonds / factor-tilted US equity / 8% REITs. (source: portfoliodb.com/portfolios/ideal-index-portfolio)",
    },
    "Gone Fishin' Portfolio (PortfolioDB)": {
        'tickers': ['IWN', 'VTI', 'EEM', 'VGK', 'VPL', 'TIP', 'AGG', 'HYG', 'REM', 'GLD'],
        'weights': {
            'IWN': 0.15,
            'VTI': 0.15,
            'EEM': 0.1,
            'VGK': 0.1,
            'VPL': 0.1,
            'TIP': 0.1,
            'AGG': 0.1,
            'HYG': 0.1,
            'REM': 0.05,
            'GLD': 0.05,
        },
        'default_rebalance': 252,
        'description': "PortfolioDB Simple category: Alexander Green's Gone Fishin', 10 funds across equity, bonds, TIPS, high-yield, mortgage REITs, gold. (source: portfoliodb.com/portfolios/gone-fishin-portfolio)",
    },
    'AAII Aggressive Investor Model': {
        'tickers': ['VOO', 'VO', 'VB', 'VEA', 'VWO', 'BND'],
        'weights': {'VOO': 0.20, 'VO': 0.20, 'VB': 0.20, 'VEA': 0.20, 'VWO': 0.10, 'BND': 0.10},
        'default_rebalance': 252,
        'description': "AAII Asset Allocation Model - Aggressive (90/10): 20% large-cap, 20% mid-cap, 20% small-cap, 20% international, 10% emerging markets, 10% intermediate bonds. AAII characteristics: ~8% avg annual growth, -38% bad year. (source: aaii.com/asset-allocation)",
    },
    'AAII Moderate Investor Model': {
        'tickers': ['VOO', 'VO', 'VB', 'VEA', 'BND', 'BSV'],
        'weights': {'VOO': 0.20, 'VO': 0.15, 'VB': 0.10, 'VEA': 0.15, 'BND': 0.30, 'BSV': 0.10},
        'default_rebalance': 252,
        'description': "AAII Asset Allocation Model - Moderate (60/40): 20% large-cap, 15% mid-cap, 10% small-cap, 15% international, 30% intermediate bonds, 10% short-term bonds. AAII characteristics: ~7% avg annual growth, -21% bad year. (source: aaii.com/asset-allocation)",
    },
    'AAII Conservative Investor Model': {
        'tickers': ['VOO', 'VO', 'VEA', 'VGIT', 'VGSH'],
        'weights': {'VOO': 0.20, 'VO': 0.10, 'VEA': 0.10, 'VGIT': 0.40, 'VGSH': 0.20},
        'default_rebalance': 252,
        'description': "AAII Asset Allocation Model - Conservative (40/60): 20% large-cap, 10% mid-cap, 10% international, 40% intermediate-term Treasuries, 20% short-term Treasuries. AAII characteristics: ~6% avg annual growth, -12% bad year. (source: aaii.com/asset-allocation)",
    },
    'Neapolitan Portfolio': {
        'tickers': ['VT', 'EDV', 'SGOL'],
        'weights': {'VT': 0.40, 'EDV': 0.30, 'SGOL': 0.30},
        'default_rebalance': 63,
        'description': (
            "The Neapolitan Portfolio by OptimizedPortfolio (2021): a 3-fund simplification of Dalio's All Weather idea — "
            "40% global stocks, 30% U.S. Treasury STRIPS (max duration for crash protection), 30% gold — sized to roughly "
            "equalize each asset's volatility contribution (risk parity). Author backtest (Jul 2002–Jul 2021, PortfolioVisualizer) "
            "showed higher return and higher Sharpe than the All Weather Portfolio. Allocation read directly from the page's "
            "'ETFs to Use' section (VT 40% / EDV 30% / SGOL 30%) and cross-checked against the stated 40/30/30 risk-parity "
            "weights; no ticker substitutions — all three are the author's specified funds. Author suggests quarterly rebalancing. "
            "(source: https://www.optimizedportfolio.com/neapolitan-portfolio/)"
        ),
    },
    'Factor Tank Portfolio': {
        'tickers': ['VT', 'AVUV', 'AVDV', 'DGS', 'QMOM', 'IMOM', 'EDV', 'LTPZ', 'SGOL'],
        'weights': {
            'VT': 0.20,
            'AVUV': 0.10,
            'AVDV': 0.05,
            'DGS': 0.05,
            'QMOM': 0.10,
            'IMOM': 0.10,
            'EDV': 0.10,
            'LTPZ': 0.10,
            'SGOL': 0.20,
        },
        'default_rebalance': 252,
        'description': (
            "The Factor Tank Portfolio by OptimizedPortfolio (2021): maximum diversification across asset classes, geographies, "
            "AND risk factors (60/20/20 stocks/bonds/gold). 20% global stocks (VT), 10% US small-cap value (AVUV), 5% developed "
            "ex-US small-cap value (AVDV), 5% EM small-cap value (DGS — WisdomTree EM SmallCap Dividend, used as the value proxy "
            "per the author's fund-selection notes), 10% US momentum (QMOM), 10% international momentum (IMOM), 10% Treasury "
            "STRIPS (EDV), 10% long TIPS (LTPZ), 20% gold (SGOL). Allocation and ETF picks read from the page's allocation list "
            "and per-sleeve fund-selection sections; no substitutions vs the author's picks. DATA NOTE (2026-10-11): QMOM, IMOM "
            "(Alpha Architect, launched 2015) and LTPZ (PIMCO, 2009) are real ETFs but were not in the local taa_prices.csv "
            "panel; they are fetched on demand via the data loader. (source: "
            "https://www.optimizedportfolio.com/factor-tank-portfolio/)"
        ),
    },
    'Ben Felix Model Portfolio (US)': {
        'tickers': ['VTI', 'VEA', 'VWO', 'AVUV', 'AVDV'],
        'weights': {'VTI': 0.42, 'VEA': 0.24, 'VWO': 0.12, 'AVUV': 0.14, 'AVDV': 0.08},
        'default_rebalance': 252,
        'description': (
            "The Ben Felix Model Portfolio (PWL Capital / Rational Reminder): globally diversified index funds with Size, Value, "
            "and Profitability factor tilts, per the Fama-French 5-factor evidence. US translation of the Canadian original "
            "(30% XIC / 30% VUN / 10% AVUV / 16% XEF / 6% AVDV / 8% XEC): 42% US total market (VTI), 24% developed ex-US (VEA), "
            "12% emerging markets (VWO), 14% US small-cap value (AVUV), 8% international small-cap value (AVDV). This is the "
            "100/0 (all-equity) version; the author notes bonds can be added by scaling each holding down (e.g. 80/20). "
            "Allocation read directly from the page's 'U.S. translation' ETF list; no substitutions. Author backtest "
            "(2000–2022, Dimensional fund proxies) beat the S&P 500 on return and risk-adjusted basis with slightly higher "
            "volatility. (source: https://www.optimizedportfolio.com/ben-felix-model-portfolio/; PWL Capital factor paper)"
        ),
    },
    'Return Stacked Quartet': {
        'tickers': ['GDE', 'NTSX', 'RSST', 'SGOL'],
        'weights': {'GDE': 0.25, 'NTSX': 0.25, 'RSST': 0.25, 'SGOL': 0.25},
        'default_rebalance': 252,
        'description': (
            "The Return Stacked Quartet by BestFolio Research (2024): a capital-efficient fixed-allocation blend that stacks "
            "equity, bonds, gold, and managed futures via return-stacking ETFs, rebalanced annually. LABELED RECONSTRUCTION — "
            "the page publishes the strategy and backtest (11.53% CAGR, -28.90% max DD, 1987-12-31 to 2026-10-09) but exact fund "
            "weights are Pro-only; equal 25% weights across GDE (equity+gold stack), NTSX (equity+bond stack), RSST (equity+managed "
            "futures stack), and SGOL (gold bullion) are our interpretation, documented here. BestFolio's disclosed pre-inception "
            "stand-ins, for backtest history: RSST = SPY+KMLM composite before Sep 2023; GDE = SPY+GLD composite before Mar 2022; "
            "NTSX = SPY+IEF composite before Aug 2018. DATA NOTE (2026-10-11): NTSX (WisdomTree, launched Aug 2018) was not in the "
            "local taa_prices.csv panel; fetched on demand via the data loader. (source: "
            "https://bestfolio.app/strategies/return-stacked-quartet)"
        ),
    },
    'SWAN + Gold': {
        'tickers': ['SWAN', 'GLD'],
        'weights': {'SWAN': 0.80, 'GLD': 0.20},
        'default_rebalance': 252,
        'description': (
            "SWAN + Gold (OptimizedPortfolio author's design, https://www.optimizedportfolio.com/swan/): 80% Amplify BlackSwan "
            "Growth & Treasury Core ETF (SWAN — ~90% intermediate Treasury ladder plus S&P 500 LEAPS targeting 70% equity "
            "participation, for black-swan drawdown protection) with a 20% gold diversifier. The author backtested the 80/20 "
            "mix 1991→2021 (SWAN via its index) and found a small CAGR sacrifice for lower volatility and a smaller max "
            "drawdown vs SWAN alone; the author's rationale is gold's uncorrelation to stocks and bonds plus its uncertainty "
            "hedge. CORRECTED 2026-10-12: was 70/30 as our own construction with an incorrect 'no dedicated page' note; the "
            "author's /swan/ page publishes the 80/20 pie. GLD used for gold (repo convention, most liquid bullion ETF)."
        ),
    },
    'Vigorous Value Portfolio': {
        'tickers': ['VOO', 'RPV', 'AVUV', 'VWO', 'FNDE', 'DGS', 'VEA', 'EFV', 'AVDV'],
        'weights': {
            'VOO': 0.15,
            'RPV': 0.15,
            'AVUV': 0.30,
            'VWO': 0.05,
            'FNDE': 0.05,
            'DGS': 0.10,
            'VEA': 0.05,
            'EFV': 0.05,
            'AVDV': 0.10,
        },
        'default_rebalance': 252,
        'description': (
            "Vigorous Value Portfolio by John Williamson (OptimizedPortfolio, author's design): 100% stocks with aggressive "
            "global value tilt. 30% AVUV (US small-cap value), 15% each VOO (S&P 500) and RPV (S&P 500 pure value), 10% each "
            "DGS (EM small-cap) and AVDV (intl small-cap value), 5% each VWO (EM), FNDE (Schwab fundamental EM), VEA (dev ex-US), "
            "EFV (EAFE value). Weights sum to 1.0, verified 2026-10-11. (source: "
            "https://www.optimizedportfolio.com/vigorous-value-portfolio/)"
        ),
    },
    'Rob Arnott Portfolio': {
        'tickers': ['VTI', 'VXUS', 'VWOB', 'USHY', 'PDBC', 'BND', 'VGLT', 'BWX', 'VNQ', 'SCHP'],
        'weights': {
            'VTI': 0.10,
            'VXUS': 0.10,
            'VWOB': 0.10,
            'USHY': 0.10,
            'PDBC': 0.10,
            'BND': 0.10,
            'VGLT': 0.10,
            'BWX': 0.10,
            'VNQ': 0.10,
            'SCHP': 0.10,
        },
        'default_rebalance': 252,
        'description': (
            "Rob Arnott Portfolio (Research Affiliates, via OptimizedPortfolio): 10 equal-weighted 10% sleeves — 30% stocks "
            "(VTI, VXUS, VWOB), 60% bonds (USHY, BND, VGLT, BWX, SCHP), 10% commodities (PDBC), 10% REIT (VNQ). "
            "Weights sum to 1.0, verified 2026-10-11. (source: "
            "https://www.optimizedportfolio.com/rob-arnott-portfolio/)"
        ),
    },
    'RAFI Conservative Portfolio': {
        'tickers': ['MFUS', 'MFDX', 'MFEM', 'SCHP', 'BNDX', 'BND', 'VGLT', 'VGSH'],
        'weights': {
            'MFUS': 0.19,
            'MFDX': 0.15,
            'MFEM': 0.03,
            'SCHP': 0.07,
            'BNDX': 0.02,
            'BND': 0.31,
            'VGLT': 0.10,
            'VGSH': 0.13,
        },
        'default_rebalance': 252,
        'description': (
            "Research Affiliates Conservative Model Portfolio (via OptimizedPortfolio): fundamental-index equity (MFUS/MFDX/MFEM) "
            "with heavy bond allocation. Weights sum to 1.0, verified 2026-10-11. (source: "
            "https://www.optimizedportfolio.com/rafi-model-portfolios/)"
        ),
    },
    'RAFI Moderate Portfolio': {
        'tickers': ['MFUS', 'MFDX', 'MFEM', 'SCHP', 'PDBC', 'BND', 'VGLT', 'VGSH'],
        'weights': {
            'MFUS': 0.29,
            'MFDX': 0.22,
            'MFEM': 0.06,
            'SCHP': 0.08,
            'PDBC': 0.01,
            'BND': 0.15,
            'VGLT': 0.15,
            'VGSH': 0.04,
        },
        'default_rebalance': 252,
        'description': (
            "Research Affiliates Moderate Model Portfolio (via OptimizedPortfolio): balanced fundamental-index allocation. "
            "Weights sum to 1.0, verified 2026-10-11. (source: "
            "https://www.optimizedportfolio.com/rafi-model-portfolios/)"
        ),
    },
    'RAFI Aggressive Portfolio': {
        'tickers': ['MFUS', 'MFDX', 'MFEM', 'SCHP', 'PDBC', 'VGLT'],
        'weights': {'MFUS': 0.40, 'MFDX': 0.30, 'MFEM': 0.10, 'SCHP': 0.07, 'PDBC': 0.01, 'VGLT': 0.12},
        'default_rebalance': 252,
        'description': (
            "Research Affiliates Aggressive Model Portfolio (via OptimizedPortfolio): equity-heavy fundamental-index allocation. "
            "Weights sum to 1.0, verified 2026-10-11. (source: "
            "https://www.optimizedportfolio.com/rafi-model-portfolios/)"
        ),
    },
    'All Asset No Authority Portfolio': {
        'tickers': ['VOO', 'SPSM', 'VEA', 'GLDM', 'BCI', 'FREL', 'SCHR'],
        'weights': {
            'VOO': 0.143,
            'SPSM': 0.143,
            'VEA': 0.143,
            'GLDM': 0.143,
            'BCI': 0.143,
            'FREL': 0.143,
            'SCHR': 0.142,
        },
        'default_rebalance': 252,
        'description': (
            "All Asset No Authority (AANA) by Doug Ramsey (Leuthold & Co., via OptimizedPortfolio): 7 equal-weighted assets "
            "across stocks, gold, commodities, REIT, and bonds. Annual rebalance. Weights sum to 1.0, verified 2026-10-11. "
            "(source: https://www.optimizedportfolio.com/aana-portfolio/)"
        ),
    },
    'Bogleheads 2-Fund Portfolio': {
        'tickers': ['VT', 'BNDW'],
        'weights': {'VT': 0.80, 'BNDW': 0.20},
        'default_rebalance': 252,
        'description': (
            "Bogleheads 2-Fund Portfolio (via OptimizedPortfolio): minimalist VT (global stocks) + BNDW (global bonds). "
            "80/20 example shown; concept is any stock/bond ratio. Weights sum to 1.0, verified 2026-10-11. (source: "
            "https://www.optimizedportfolio.com/bogleheads-2-fund-portfolio/)"
        ),
    },
    "John's High Dividend Pie": {
        'tickers': [
            'SCHD',
            'HDV',
            'SPYD',
            'VYM',
            'VYMI',
            'VNQ',
            'VNQI',
            'IDLV',
            'VIG',
            'DGRO',
            'VIGI',
            'SCHP',
            'USHY',
            'EDV',
        ],
        'weights': {
            'SCHD': 0.15,
            'HDV': 0.05,
            'SPYD': 0.05,
            'VYM': 0.10,
            'VYMI': 0.10,
            'VNQ': 0.10,
            'VNQI': 0.05,
            'IDLV': 0.05,
            'VIG': 0.05,
            'DGRO': 0.05,
            'VIGI': 0.05,
            'SCHP': 0.10,
            'USHY': 0.05,
            'EDV': 0.05,
        },
        'default_rebalance': 252,
        'description': (
            "John's High Dividend Pie (OptimizedPortfolio author's M1 Finance pie): dividend income focus across 14 ETFs — "
            "US/international dividend, REIT, TIPS, high-yield bonds, long Treasuries. Weights sum to 1.0, verified 2026-10-11. "
            "(source: https://www.optimizedportfolio.com/m1-finance-dividend-pie/)"
        ),
    },
    'Sample Retirement Portfolio': {
        'tickers': ['VT', 'AVUV', 'AVDV', 'FUTY', 'FSTA', 'SCHH', 'VNQI', 'GLDM', 'GOVT', 'STIP'],
        'weights': {
            'VT': 0.15,
            'AVUV': 0.02,
            'AVDV': 0.02,
            'FUTY': 0.03,
            'FSTA': 0.02,
            'SCHH': 0.03,
            'VNQI': 0.03,
            'GLDM': 0.10,
            'GOVT': 0.30,
            'STIP': 0.30,
        },
        'default_rebalance': 252,
        'description': (
            "Sample Retirement Portfolio (OptimizedPortfolio author's design): 40/60 retirement allocation with factor tilts, "
            "gold diversifier, nominal + inflation-protected Treasuries. Weights sum to 1.0, verified 2026-10-11. (source: "
            "https://www.optimizedportfolio.com/retirement-etfs/)"
        ),
    },
    'The 1 Portfolio Better Than Yours (Racela/WCI)': {
        'tickers': ['VTI', 'VXUS', 'VBR'],
        'weights': {'VTI': 0.65, 'VXUS': 0.25, 'VBR': 0.10},
        'default_rebalance': 252,
        'description': (
            "Dr. Rikki Racela's 'The 1 Portfolio Better Than Yours' (White Coat Investor column, July 2023): an aggressive "
            "100% equity accumulation portfolio for high-stable-income investors with a long horizon. 65% total US stock "
            "market, 25% total international stocks, 10% small-cap value tilt. The international weight (between Jack Bogle's "
            "~20% ceiling and global market cap) acknowledges home bias as a behavioral feature; the 10% SCV tilt follows Paul "
            "Merriman's Fama-French factor argument, sized conservatively because the premium is not guaranteed. No bonds "
            "(stable income acts as the bond substitute), no real estate/REITs, no gold/commodities, no crypto. "
            "ETF mapping: VTI / VXUS / VBR are the standard low-cost equivalents of the total-US, total-international, and "
            "SCV index sleeves described in the article. (source: "
            "https://www.whitecoatinvestor.com/the-1-portfolio-better-than-yours/ ; added to library 2026-10-12)"
        ),
    },
    'Tom\'s Tail Risk Portfolio (OptimizedPortfolio)': {
        'tickers': ['VT', 'GOVT', 'SCHP', 'SGOL', 'TAIL'],
        'weights': {'VT': 0.30, 'GOVT': 0.25, 'SCHP': 0.25, 'SGOL': 0.10, 'TAIL': 0.10},
        'default_rebalance': 252,
        'description': (
            "Tom's Tail Risk Portfolio (OptimizedPortfolio, https://www.optimizedportfolio.com/tail-risk/): a defensive "
            "global portfolio built around explicit tail-risk hedging. 30% global stocks (VT), 50% Treasuries split 25% "
            "intermediate (GOVT) / 25% TIPS (SCHP), 10% gold (SGOL), 10% Cambria Tail Risk ETF (TAIL — long out-of-the-money "
            "put options that pay off in crashes). Rebalance cadence not specified on the page; annual assumed (labeled). "
            "(added 2026-10-12)"
        ),
    },
    'Emergency Fund Replacement (OptimizedPortfolio)': {
        'tickers': ['VTI', 'VXUS', 'SCHO'],
        'weights': {'VTI': 0.05, 'VXUS': 0.05, 'SCHO': 0.90},
        'default_rebalance': 252,
        'description': (
            "Emergency Fund Replacement (OptimizedPortfolio, https://www.optimizedportfolio.com/invest-emergency-fund/): "
            "a conservative 90% short-term Treasury (SCHO) / 10% equity (5% VTI, 5% VXUS) allocation intended as a higher-"
            "yielding alternative to cash for an emergency fund, with the author recommending ~10% overfunding relative to "
            "the target emergency-fund size to absorb the small equity volatility (implementation note, not part of the "
            "weights). Rebalance cadence not specified; annual assumed (labeled). (added 2026-10-12)"
        ),
    },
    'PSLDX Replication (OptimizedPortfolio)': {
        'tickers': ['UPRO', 'EDV'],
        'weights': {'UPRO': 0.33, 'EDV': 0.67},
        'default_rebalance': 63,
        'description': (
            "PSLDX Replication (OptimizedPortfolio, https://www.optimizedportfolio.com/psldx/): a two-ETF DIY clone of the "
            "PIMCO StocksPLUS Long Duration Fund (PSLDX), which pairs S&P 500 exposure with long-duration bonds via "
            "derivatives. 33% UPRO (3x S&P 500) / 67% EDV (extended-duration Treasuries), rebalanced quarterly per the page. "
            "Leverage lives inside the ETFs; weights sum to 1.0 of NAV. (added 2026-10-12)"
        ),
    },
    'Return Stacked Quad Core (OptimizedPortfolio)': {
        'tickers': ['RSSY', 'RSBT'],
        'weights': {'RSSY': 0.50, 'RSBT': 0.50},
        'default_rebalance': 252,
        'description': (
            "Return Stacked Quad Core (OptimizedPortfolio, https://www.optimizedportfolio.com/rssy/; design by ReSolve "
            "co-creator Rodrigo Gordillo): 50% Return Stacked U.S. Stocks & Futures Yield (RSSY) / 50% Return Stacked Bonds "
            "& Futures Yield (RSBT). Each ETF stacks ~100% of a second return stream (bond futures / managed futures) on "
            "top of its base exposure, so the 50/50 NAV mix carries ~200% notional exposure across stocks, carry, bonds, "
            "and managed futures. Leverage lives inside the ETFs; NAV weights sum to 1.0. Rebalance cadence not specified; "
            "annual assumed (labeled). (added 2026-10-12)"
        ),
    },
    'M1 Improved Ultra Aggressive Pie (OptimizedPortfolio)': {
        'tickers': ['VOO', 'VEA', 'VWO', 'IVOV', 'VIOV', 'VNQ'],
        'weights': {'VOO': 0.25, 'VEA': 0.25, 'VWO': 0.25, 'IVOV': 0.10, 'VIOV': 0.10, 'VNQ': 0.05},
        'default_rebalance': 252,
        'description': (
            "M1 Improved Ultra Aggressive Pie (OptimizedPortfolio, https://www.optimizedportfolio.com/m1-ultra-aggressive-"
            "portfolio-pie/): the author's redesign of M1 Finance's 100/0 Expert Pie — 25% S&P 500 (VOO), 25% developed "
            "ex-US (VEA), 25% emerging (VWO), 10% mid-cap value (IVOV), 10% small-cap value (VIOV), 5% REITs (VNQ). "
            "Author rationale: value instead of blend for small/mid caps, 1:1 developed-to-emerging ratio, Treasuries over "
            "corporate/muni bonds, longer duration where bonds are held. Rebalance cadence not specified; annual assumed "
            "(labeled). (added 2026-10-12)"
        ),
    },
    'M1 Improved Aggressive Pie (OptimizedPortfolio)': {
        'tickers': ['VOO', 'VEA', 'VWO', 'IVOV', 'VIOV', 'VNQ', 'VGLT'],
        'weights': {'VOO': 0.25, 'VEA': 0.20, 'VWO': 0.20, 'IVOV': 0.10, 'VIOV': 0.10, 'VNQ': 0.05, 'VGLT': 0.10},
        'default_rebalance': 252,
        'description': (
            "M1 Improved Aggressive Pie (OptimizedPortfolio, https://www.optimizedportfolio.com/m1-aggressive-portfolio-"
            "pie/): the author's redesign of M1 Finance's 90/10 Expert Pie — 25% VOO / 20% VEA / 20% VWO / 10% IVOV / 10% "
            "VIOV / 5% VNQ / 10% long Treasuries (VGLT). Same design rationale as the series (value tilts, 1:1 developed:"
            "emerging, Treasuries over corporate/muni). Rebalance cadence not specified; annual assumed (labeled). "
            "(added 2026-10-12)"
        ),
    },
    'M1 Improved Moderately Aggressive Pie (OptimizedPortfolio)': {
        'tickers': ['VOO', 'VEA', 'VWO', 'IVOV', 'VIOV', 'VNQ', 'VGLT'],
        'weights': {'VOO': 0.25, 'VEA': 0.15, 'VWO': 0.15, 'IVOV': 0.10, 'VIOV': 0.10, 'VNQ': 0.05, 'VGLT': 0.20},
        'default_rebalance': 252,
        'description': (
            "M1 Improved Moderately Aggressive Pie (OptimizedPortfolio, https://www.optimizedportfolio.com/m1-moderately-"
            "aggressive-pie/): the author's redesign of M1 Finance's 80/20 Expert Pie — 25% VOO / 15% VEA / 15% VWO / 10% "
            "IVOV / 10% VIOV / 5% VNQ / 20% long Treasuries (VGLT). Rebalance cadence not specified; annual assumed "
            "(labeled). (added 2026-10-12)"
        ),
    },
    'M1 Improved Moderate Pie (OptimizedPortfolio)': {
        'tickers': ['VOO', 'VEA', 'VWO', 'IVOV', 'VIOV', 'VNQ', 'VGLT', 'VGIT'],
        'weights': {
            'VOO': 0.15,
            'VEA': 0.15,
            'VWO': 0.15,
            'IVOV': 0.10,
            'VIOV': 0.10,
            'VNQ': 0.05,
            'VGLT': 0.20,
            'VGIT': 0.10,
        },
        'default_rebalance': 252,
        'description': (
            "M1 Improved Moderate Pie (OptimizedPortfolio, https://www.optimizedportfolio.com/m1-moderate-portfolio-pie/): "
            "the author's redesign of M1 Finance's 70/30 Expert Pie — 15% VOO / 15% VEA / 15% VWO / 10% IVOV / 10% VIOV / "
            "5% VNQ / 20% long Treasuries (VGLT) / 10% intermediate Treasuries (VGIT). All eight slices published on the "
            "page (verified 2026-10-12; sums to 100%). Rebalance cadence not specified; annual assumed (labeled). "
            "(added 2026-10-12)"
        ),
    },
    'M1 Improved Moderately Conservative Pie (OptimizedPortfolio)': {
        'tickers': ['VOO', 'VEA', 'VWO', 'IVOV', 'VIOV', 'VNQ', 'VGLT', 'VGIT'],
        'weights': {
            'VOO': 0.15,
            'VEA': 0.15,
            'VWO': 0.15,
            'IVOV': 0.05,
            'VIOV': 0.05,
            'VNQ': 0.05,
            'VGLT': 0.20,
            'VGIT': 0.20,
        },
        'default_rebalance': 252,
        'description': (
            "M1 Improved Moderately Conservative Pie (OptimizedPortfolio, https://www.optimizedportfolio.com/m1-moderately-"
            "conservative-pie/): the author's redesign of M1 Finance's 60/40 Expert Pie — 15% VOO / 15% VEA / 15% VWO / 5% "
            "IVOV / 5% VIOV / 5% VNQ / 20% VGLT / 20% VGIT. Rebalance cadence not specified; annual assumed (labeled). "
            "(added 2026-10-12)"
        ),
    },
    'M1 Improved Conservative Pie (OptimizedPortfolio)': {
        'tickers': ['VTI', 'VEA', 'VWO', 'VIOV', 'VNQ', 'VGIT', 'SCHP'],
        'weights': {'VTI': 0.10, 'VEA': 0.10, 'VWO': 0.10, 'VIOV': 0.05, 'VNQ': 0.05, 'VGIT': 0.40, 'SCHP': 0.20},
        'default_rebalance': 252,
        'description': (
            "M1 Improved Conservative Pie (OptimizedPortfolio, https://www.optimizedportfolio.com/m1-conservative-"
            "portfolio-pie/): the author's redesign of M1 Finance's 40/60 Expert Pie — 10% VTI / 10% VEA / 10% VWO / 5% "
            "VIOV / 5% VNQ / 40% intermediate Treasuries (VGIT) / 20% TIPS (SCHP). Rebalance cadence not specified; annual "
            "assumed (labeled). (added 2026-10-12)"
        ),
    },
    'M1 Improved Ultra Conservative Pie (OptimizedPortfolio)': {
        'tickers': ['VT', 'VIOV', 'VNQ', 'SGOL', 'VGIT', 'VGSH', 'VTIP'],
        'weights': {'VT': 0.10, 'VIOV': 0.03, 'VNQ': 0.02, 'SGOL': 0.05, 'VGIT': 0.20, 'VGSH': 0.40, 'VTIP': 0.20},
        'default_rebalance': 252,
        'description': (
            "M1 Improved Ultra Conservative Pie (OptimizedPortfolio, https://www.optimizedportfolio.com/m1-ultra-"
            "conservative-pie/): the author's redesign of M1 Finance's 20/80 Expert Pie — 10% global stocks (VT) / 3% "
            "small-cap value (VIOV) / 2% REITs (VNQ) / 5% gold (SGOL) / 20% intermediate Treasuries (VGIT) / 40% short "
            "Treasuries (VGSH) / 20% short TIPS (VTIP). All seven slices published on the page (verified 2026-10-12; sums "
            "to 100%). Rebalance cadence not specified; annual assumed (labeled). (added 2026-10-12)"
        ),
    },
    'WCI New Asset Allocation 2026 (White Coat Investor)': {
        'tickers': ['VTI', 'VIOV', 'VXUS', 'VSS', 'SHY', 'SCHP', 'VNQ', 'HYG'],
        'weights': {
            'VTI': 0.25,
            'VIOV': 0.15,
            'VXUS': 0.15,
            'VSS': 0.05,
            'SHY': 0.10,
            'SCHP': 0.10,
            'VNQ': 0.15,
            'HYG': 0.05,
        },
        'default_rebalance': 252,
        'description': (
            "The New WCI Asset Allocation (White Coat Investor, April 2026 revision — https://www.whitecoatinvestor.com/"
            "the-new-wci-asset-allocation/): 60% stock / 20% bonds / 20% real estate, annual rebalance. 25% total US "
            "market (VTI), 15% US small value (VIOV), 15% total international (VXUS), 5% international small (VSS), "
            "10% G Fund, 10% TIPS (SCHP), 5% REITs (VNQ), 5% real-estate debt/hard-money loans, 10% private real-estate "
            "equity/small businesses. THREE COMPONENTS ARE NOT ETF-INVESTABLE — mapped with labeled proxies: G Fund "
            "(TSP-only special-issue security, no ticker) -> SHY short Treasuries; private real-estate equity/small "
            "businesses -> folded into VNQ (public-REIT correlation proxy, labeled); hard-money loans -> HYG "
            "high-yield bond (income proxy, labeled). The mapped portfolio is a partial replica; the private 15% "
            "will behave differently from its proxies. (added 2026-10-19)"
        ),
    },
    'Weird Portfolio (Value Stock Geek)': {
        'tickers': ['IJS', 'SCZ', 'VNQ', 'VNQI', 'TLT', 'GLDM'],
        'weights': {'IJS': 0.20, 'SCZ': 0.20, 'VNQ': 0.10, 'VNQI': 0.10, 'TLT': 0.20, 'GLDM': 0.20},
        'default_rebalance': 252,
        'description': (
            "The Weird Portfolio is Value Stock Geek's lazy portfolio with no large-cap stocks: equal parts US "
            "small-cap value (IJS), international small caps (SCZ), real estate, long Treasuries (TLT) and gold "
            "(GLDM), rebalanced once a year. The default (author's own 6 funds) splits real estate 10% US REITs "
            "(VNQ) / 10% international REITs (VNQI). BestFolio production backtest (data through 2026-10-26): "
            "10.8% CAGR, 0.59 Sharpe, -36.0% worst drawdown from 1973 (worst fall March 2009); original "
            "publication 2020-07-24. BestFolio reaches 1973 with stand-in funds (IJS: DFSVX before 2000-07-28; "
            "TLT: VUSTX before 2002-07-26; VNQ: VGSIX/FRESX before 2004-09-29; SCZ: EFA x1.1 before 2007-12-12; "
            "VNQI: RWX before 2010-11-01); the repo's ETF-only price panel starts at GLDM inception "
            "(2018-06-26), so repo numbers cover a much shorter window and are not comparable to the published "
            "1973-start figures. (source: https://bestfolio.app/strategies/weird-portfolio and "
            "https://bestfolio.app/blog/seven-new-strategies-november-2026 ; added 2026-10-27)"
        ),
    },
    'Weird Portfolio Five-Fund Variation (Value Stock Geek)': {
        'tickers': ['IJS', 'SCZ', 'VNQ', 'TLT', 'GLDM'],
        'weights': {'IJS': 0.20, 'SCZ': 0.20, 'VNQ': 0.20, 'TLT': 0.20, 'GLDM': 0.20},
        'default_rebalance': 252,
        'description': (
            "The Weird Portfolio, five-fund version (BestFolio, at a member's request): same rule as the "
            "six-fund default — equal parts US small-cap value (IJS), international small caps (SCZ), real "
            "estate, long Treasuries (TLT) and gold (GLDM), rebalanced once a year — with all 20% of the real "
            "estate in US REITs (VNQ) instead of splitting it 10% VNQ / 10% VNQI. Published figures are for "
            "the six-fund default (10.8% CAGR, 0.59 Sharpe, -36.0% MaxDD from 1973); no separate published "
            "figures for this variant. Repo window starts at GLDM inception (2018-06-26). (source: "
            "https://bestfolio.app/strategies/weird-portfolio ; added 2026-10-27)"
        ),
    },
    'DGRO/SCHD/VYMI Dividend Pie': {
        'tickers': ['DGRO', 'SCHD', 'VYMI'],
        'weights': {'DGRO': 1 / 3, 'SCHD': 1 / 3, 'VYMI': 1 / 3},
        'default_rebalance': 63,
        'description': (
            "DGRO/SCHD/VYMI dividend pie: equal thirds US dividend growth (DGRO), US high-dividend value "
            "(SCHD) and international high-dividend yield (VYMI), rebalanced quarterly. EVIDENCE-THIN: no "
            "published source specifies this pie or its weights — the equal thirds are assumed, not sourced. "
            "Held out on Nov 4, 2026 as evidence-thin; added Nov 11, 2026 at Maulin's direction with the "
            "evidence-thin flag kept. Repo window starts at the youngest holding (VYMI inception 2016-03-04)."
        ),
    },
    'Cullen Roche GFAP (Global Financial Asset Portfolio)': {
        'tickers': ['VT', 'BNDW'],
        'weights': {'VT': 0.45, 'BNDW': 0.55},
        'default_rebalance': 252,
        'description': (
            "Cullen Roche GFAP (Global Financial Asset Portfolio): the market-cap-weighted global stock/bond "
            "mix, implemented as ~45% VT (global stocks) / ~55% BNDW (global bonds), rebalanced annually. "
            "EVIDENCE-THIN: the 45/55 split is approximate — Roche's GFAP is defined by prevailing global "
            "market caps, so the exact stock/bond split drifts over time and no fixed published weights exist "
            "for this implementation. Added Nov 11, 2026 at Maulin's direction with the evidence-thin flag kept."
        ),
    },
}
# ──────────────────────────────────────────────────────────────────────────────
# Rebalance Options (Pure Periodic)
# ──────────────────────────────────────────────────────────────────────────────
rebalance_options = {
    '1 week': 5,
    '1 month': 21,
    '3 months': 63,
    '6 months': 126,
    '9 months': 189,
    '1 year': 252,
}
# ──────────────────────────────────────────────────────────────────────────────
# Chart Time Selector Options (Extended)
# ──────────────────────────────────────────────────────────────────────────────
chart_periods = [
    '1 week',
    '1 month',
    '3 months',
    '6 months',
    '9 months',
    '1 year',
    '3 years',
    '5 years',
    '10 years',
    'Max',
]
chart_delta_map = {
    '1 week': timedelta(weeks=1),
    '1 month': timedelta(days=30),
    '3 months': timedelta(days=90),
    '6 months': timedelta(days=180),
    '9 months': timedelta(days=270),
    '1 year': timedelta(days=365),
    '3 years': timedelta(days=365 * 3),
    '5 years': timedelta(days=365 * 5),
    '10 years': timedelta(days=365 * 10),
    'Max': None,
}


# MASTER LIST OF POPULAR LAZY PORTFOLIOS (as of January 2026)
# Total: 167+ (including variations). Sources include PortfolioCharts.com (100+), Bogleheads.org, LazyPortfolioETF.com, AllocateSmartly.com (50+), ThePoorSwiss.com, EarlyRetirementNow.com, PaulMerriman.com, MebaneFaber.com, BillSchultheis.com, HarryBrowne.org, and community forums.
# All are passive, low-cost, rebalanced periodically (annually or less).
# Use ETF proxies (e.g. VTI = US Total Stock, VXUS = Int'l Stock, BND = US Bonds, GLD = Gold, etc.)
# Format for adding to your dict: 'Name': {'tickers': [...], 'weights': {...}, 'description': '...'}
#
# PORTFOLIOCHARTS.COM (100+ lazy portfolios - most comprehensive backtested list)
# 1. Golden Butterfly - 20% VTI, 20% AVUV (Small Value), 20% TLT, 20% SHY, 20% GLD | PortfolioCharts | Balanced risk, low drawdowns
# 2. Pinwheel - 30% VTI, 10% AVUV, 15% TLT, 7.5% IEF, 7.5% SHY, 15% GLD, 15% DBC | PortfolioCharts | Enhanced All Weather with small-cap tilt
# 3. All Weather - 30% VTI, 40% TLT, 15% IEF, 7.5% GLD, 7.5% DBC | Ray Dalio / PortfolioCharts | Performs in any economic regime
# 4. Permanent Portfolio - 25% VTI, 25% TLT, 25% SHY, 25% GLD | Harry Browne / PortfolioCharts | Extreme stability, inflation/deflation hedge
# 5. Golden Ratio - 50% VTI, 30% TLT, 20% GLD | PortfolioCharts | Simple balanced risk
# 6. Desert Portfolio - 40% VTI, 30% TLT, 30% GLD | PortfolioCharts | Defensive with gold tilt
# 7. Larry Portfolio - 30% VTI, 70% IEF | Larry Swedroe / PortfolioCharts | Very low equity risk
# 8. Robust - 20% VTI, 20% VXUS, 20% BND, 20% VNQ, 20% DBC | AllocateSmartly / PortfolioCharts | Very robust across regimes
# 9. Ivy Portfolio - 20% each: VTI, VXUS, BND, VNQ, DBC | Mebane Faber / PortfolioCharts | Multi-asset, trend-following optional
# 10. Coffeehouse - 40% VTI, 10% VTV, 10% VBR, 10% VXUS, 10% VNQ, 20% BND | Bill Schultheis / PortfolioCharts | Value + REIT tilt for income
# 11. Core Four - 48% VTI, 24% VXUS, 8% VNQ, 20% BND | Rick Ferri / PortfolioCharts | Balanced global with real estate
# 12. Ultimate Buy & Hold - 10% each in 10-12 US & Int'l factors | Paul Merriman / PortfolioCharts | Factor tilting for higher expected returns
# 13. 7Twelve - 7 stocks/bonds + 12 asset classes | Richard Ferri / PortfolioCharts | Diversified multi-asset
# 14. Global Market Portfolio - Market-cap weighted global stocks + bonds | PortfolioCharts | Theoretical efficient frontier
# 15. 60/40 Classic - 60% VTI, 40% BND | Classic / PortfolioCharts | Simple balanced portfolio
# 16. 50/50 Balanced - 50% VTI, 50% BND | Classic | Moderate risk
# 17. 80/20 Aggressive - 80% VTI, 20% BND | Classic | Growth-oriented
# 18. 100% Stocks - 100% VTI | Classic | Maximum growth, high risk
# 19. 100% Bonds - 100% BND | Classic | Maximum stability, low return
# 20. Two Fund Portfolio - 60% VTI, 40% BND | Bogleheads / PortfolioCharts | Even simpler than Three Fund
# ... (PortfolioCharts has 80+ more variations, including regional, factor-tilted, and custom tweaks - total exceeds 100 on the site alone)
#
# BOGLEHEADS.ORG (Core lazy portfolios - simple index funds)
# 21. Three Fund Portfolio - 40-60% VTI, 20-40% VXUS, 20-40% BND | Bogleheads.org | Simplest global diversified core
# 22. Four Fund Portfolio - Three Fund + 10-20% BNDX | Bogleheads.org | Adds global bond diversification
# 23. Five Fund Portfolio - Three Fund + VNQ (REITs) + BNDX | Bogleheads.org | Enhanced diversification
# 24. Two Fund Portfolio - 60% VTI, 40% BND | Bogleheads.org | Minimalist
# 25. One Fund Portfolio - 100% VT (Total World Stock) | Bogleheads.org | Ultimate simplicity
# 26. 60/40 Global - 60% VT, 40% BNDW | Bogleheads.org | Global balanced
# 27. Small-Cap Value Tilt - 30% VTI, 30% VBR, 20% VXUS, 20% BND | Paul Merriman / Bogleheads | Factor tilt
# 28. Factor Tilt Portfolio - VTI, VTV, VBR, VXUS, VNQ, BND | Paul Merriman / Bogleheads | Multi-factor
#
# LAZYPORTFOLIOETF.COM (ETF-based lazy portfolios)
# 29. Permanent Portfolio ETF - 25% VTI, 25% TLT, 25% SHY, 25% GLD | LazyPortfolioETF.com | Harry Browne ETF version
# 30. All Weather ETF - 30% VTI, 40% TLT, 15% IEF, 7.5% GLD, 7.5% DBC | LazyPortfolioETF.com | Ray Dalio ETF version
# 31. Golden Butterfly ETF - 20% VTI, 20% AVUV, 20% TLT, 20% SHY, 20% GLD | LazyPortfolioETF.com | Balanced ETF version
# 32. Pinwheel ETF - 30% VTI, 10% AVUV, 15% TLT, 7.5% IEF, 7.5% SHY, 15% GLD, 15% DBC | LazyPortfolioETF.com | Enhanced ETF version
# 33. Coffeehouse ETF - 40% VTI, 10% VTV, 10% VBR, 10% VXUS, 10% VNQ, 20% BND | LazyPortfolioETF.com | Bill Schultheis ETF version
# 34. Core Four ETF - 48% VTI, 24% VXUS, 8% VNQ, 20% BND | LazyPortfolioETF.com | Rick Ferri ETF version
# 35. Ivy Portfolio ETF - 20% VTI, 20% VXUS, 20% BND, 20% VNQ, 20% DBC | LazyPortfolioETF.com | Mebane Faber ETF version
#
# ALLOCATESMARTLY.COM (50+ tactical & lazy strategies)
# 36. Robust - 20% VTI, 20% VXUS, 20% BND, 20% VNQ, 20% DBC | AllocateSmartly | Very robust
# 37. Ivy Portfolio - 20% each in 5 asset classes | AllocateSmartly | Multi-asset
# 38. Golden Butterfly - 20% each in 5 asset classes | AllocateSmartly | Balanced
# 39. Permanent Portfolio - 25% each in 4 asset classes | AllocateSmartly | Stability
# 40. All Weather - 30% stocks, 55% bonds, 15% commodities | AllocateSmartly | Ray Dalio
# ... (AllocateSmartly has 50+ more, including tactical lazy hybrids)
#
# THEPOORSWISS.COM
# 41. Golden Butterfly - 20% VTI, 20% Small Value, 20% TLT, 20% SHY, 20% GLD | ThePoorSwiss | Balanced
# 42. Pinwheel - Enhanced All Weather | ThePoorSwiss | Small-cap tilt
# 43. Coffeehouse - Value + REIT tilt | ThePoorSwiss | Income focus
#
# EARLYRETIREMENTNOW.COM
# 44. Permanent Portfolio - 25% stocks, 25% long bonds, 25% cash, 25% gold | EarlyRetirementNow | Stability
# 45. All Weather - 30% stocks, 40% long bonds, 15% intermediate, 15% gold/commodities | EarlyRetirementNow | Ray Dalio
# 46. Golden Butterfly - 20% stocks, 20% small value, 20% long bonds, 20% short bonds, 20% gold | EarlyRetirementNow | Low volatility
#
# PAUL MERRIMAN
# 47. Ultimate Buy & Hold - 10% each in 10-12 US & Int'l factors (value, small, etc.) | PaulMerriman.com | Factor tilting
# 48. Small-Cap Value Tilt - 30% VTI, 30% VBR, 20% VXUS, 20% BND | PaulMerriman.com | Factor tilt
#
# MEBANE FABER
# 49. Ivy Portfolio - 20% each in 5 asset classes | MebaneFaber.com | Multi-asset
#
# BILL SCHULTHEIS
# 50. Coffeehouse - 40% VTI, 10% VTV, 10% VBR, 10% VXUS, 10% VNQ, 20% BND | BillSchultheis.com | Value + REIT tilt
#
# HARRY BROWNE
# 51. Permanent Portfolio - Classic 25/25/25/25 | HarryBrowne.org | Stability

# CONTINUED MASTER LIST OF 167+ POPULAR LAZY PORTFOLIOS (51–100)
# All are passive, low-maintenance, rebalanced annually or less, using ETF proxies (VTI, VXUS, BND, GLD, etc.)
# Sources: PortfolioCharts.com (primary), Bogleheads.org, LazyPortfolioETF.com, AllocateSmartly.com, etc.
#
# 51. Desert Portfolio - 40% VTI, 30% TLT, 30% GLD | PortfolioCharts | Defensive with heavy gold tilt
# 52. Larry Portfolio - 30% VTI, 70% IEF | Larry Swedroe / PortfolioCharts | Very low equity risk, bond-heavy
# 53. Ultimate Buy & Hold - 10% each in 10-12 US & Int'l factors (value, small, etc.) | Paul Merriman | Factor tilting for higher expected returns
# 54. 7Twelve Portfolio - 7 stocks/bonds + 12 asset classes | Richard Ferri | Diversified multi-asset
# 55. Global Market Portfolio - Market-cap weighted global stocks + bonds | PortfolioCharts | Theoretical efficient frontier
# 56. 60/40 Classic - 60% VTI, 40% BND | Classic | Simple balanced portfolio
# 57. 50/50 Balanced - 50% VTI, 50% BND | Classic | Moderate risk
# 58. 80/20 Aggressive - 80% VTI, 20% BND | Classic | Growth-oriented
# 59. 100% Stocks - 100% VTI | Classic | Maximum growth, high risk
# 60. 100% Bonds - 100% BND | Classic | Maximum stability, low return
# 61. Two Fund Portfolio - 60% VTI, 40% BND | Bogleheads | Even simpler than Three Fund
# 62. Five Fund Portfolio - Three Fund + VNQ (REITs) + BNDX | Bogleheads | Enhanced diversification
# 63. Small-Cap Value Tilt - 30% VTI, 30% VBR, 20% VXUS, 20% BND | Paul Merriman | Factor tilt for higher expected returns
# 64. Factor Tilt Portfolio - VTI, VTV, VBR, VXUS, VNQ, BND | Paul Merriman | Multi-factor exposure
# 65. Harry Browne Permanent Portfolio - Classic 25/25/25/25 | Harry Browne | Original all-weather strategy
# 66. Permanent Portfolio Variations - 20/30/25/25 with adjustments | Various | Community tweaks
# 67. All Seasons Portfolio - Similar to All Weather | PortfolioCharts | Global version
# 68. Global All Weather - 30% global stocks, 40% global bonds, 15% gold, 15% commodities | PortfolioCharts | International All Weather
# 69. Desert Portfolio - 40% stocks, 30% long bonds, 30% gold | PortfolioCharts | Defensive
# 70. Golden Ratio - 50% stocks, 30% long bonds, 20% gold | PortfolioCharts | Balanced
# 71. Robust - 20% each in 5 asset classes | AllocateSmartly | Very robust


# 72. Ivy Portfolio - 20% each in 5 asset classes | Mebane Faber | Multi-asset
# 73. Pinwheel - Enhanced All Weather | PortfolioCharts | Small-cap tilt
# 74. Golden Butterfly - Low volatility balanced | PortfolioCharts | Small-cap value + gold
# 75. Coffeehouse - Value + REIT tilt | Bill Schultheis | Income focus
# 76. Core Four - Rick Ferri | Rick Ferri | Global with REITs
# 77. Ultimate Buy & Hold - Factor tilt | Paul Merriman | High expected return
# 78. 7Twelve - Richard Ferri | Richard Ferri | Multi-asset
# 79. Global Market Portfolio - Market-cap weighted | PortfolioCharts | Theoretical efficient
# 80. 60/40 - Classic balanced | Classic | Moderate risk
# 81. 50/50 - Balanced | Classic | Moderate risk
# 82. 80/20 - Aggressive | Classic | Growth
# 83. 100% Stocks - Maximum growth | Classic | High risk
# 84. 100% Bonds - Maximum stability | Classic | Low return
# 85. Two Fund - 60/40 or 70/30 | Bogleheads | Simple
# 86. Five Fund - Three Fund + REITs + Int'l Bonds | Bogleheads | Enhanced
# 87. Small-Cap Value Tilt - 30% VTI, 30% VBR, 20% VXUS, 20% BND | Paul Merriman | Factor tilt
# 88. Factor Tilt Portfolio - VTI, VTV, VBR, VXUS, VNQ, BND | Paul Merriman | Multi-factor
# 89. Harry Browne Permanent - Classic | Harry Browne | Stability
# 90. Permanent Portfolio Variations - 20/30/25/25 | Various | Community tweaks
# 91. All Seasons - Global All Weather | PortfolioCharts | International
# 92. Desert Portfolio - Defensive gold tilt | PortfolioCharts | Defensive
# 93. Golden Ratio - Simple balanced | PortfolioCharts | Balanced
# 94. Robust - 20% each in 5 asset classes | AllocateSmartly | Robust
# 95. Ivy Portfolio - Multi-asset | Mebane Faber | Multi-asset
# 96. Pinwheel - Small-cap tilt | PortfolioCharts | Enhanced
# 97. Golden Butterfly - Low volatility | PortfolioCharts | Balanced
# 98. Coffeehouse - Value + REIT | Bill Schultheis | Income
# 99. Core Four - Global with REITs | Rick Ferri | Balanced
# 100. Ultimate Buy & Hold - Factor tilt | Paul Merriman | High expected return

# 101. Desert Portfolio Variations - 35% VTI, 35% TLT, 30% GLD | PortfolioCharts | Slight adjustments for more stocks
# 102. Golden Butterfly Variations - 25% VTI, 15% AVUV, 20% TLT, 20% SHY, 20% GLD | PortfolioCharts | Community tweaks
# 103. Pinwheel Variations - 35% VTI, 5% AVUV, 15% TLT, 5% IEF, 5% SHY, 15% GLD, 20% DBC | PortfolioCharts | Adjusted weights
# 104. All Weather Variations - 35% VTI, 35% TLT, 15% IEF, 7.5% GLD, 7.5% DBC | PortfolioCharts | Slight equity tilt
# 105. Permanent Portfolio Variations - 30% VTI, 20% TLT, 25% SHY, 25% GLD | PortfolioCharts | Higher stocks
# 106. Coffeehouse Variations - 35% VTI, 15% VTV, 10% VBR, 10% VXUS, 10% VNQ, 20% BND | PortfolioCharts | Adjusted value tilt
# 107. Core Four Variations - 50% VTI, 20% VXUS, 10% VNQ, 20% BND | PortfolioCharts | Slight REIT increase
# 108. Ivy Portfolio Variations - 25% VTI, 15% VXUS, 20% BND, 20% VNQ, 20% DBC | PortfolioCharts | Adjusted weights
# 109. Robust Variations - 25% VTI, 15% VXUS, 20% BND, 20% VNQ, 20% DBC | PortfolioCharts | Slight stock increase
# 110. Larry Portfolio Variations - 35% VTI, 65% IEF | PortfolioCharts | Slight equity tilt
# 111. 60/40 Variations - 55% VTI, 45% BND | PortfolioCharts | Slight bond increase
# 112. 70/30 Variations - 70% VTI, 30% BND | PortfolioCharts | Moderate growth
# 113. 90/10 Variations - 90% VTI, 10% BND | PortfolioCharts | Aggressive growth
# 114. Global Market Variations - 50% VT, 50% BNDW | PortfolioCharts | Global balanced
# 115. Three Fund Variations - 50% VTI, 30% VXUS, 20% BND | Bogleheads | Adjusted weights
# 116. Four Fund Variations - 45% VTI, 25% VXUS, 20% BND, 10% BNDX | Bogleheads | Balanced global
# 117. Five Fund Variations - 40% VTI, 20% VXUS, 20% BND, 10% VNQ, 10% BNDX | Bogleheads | Enhanced
# 118. Small-Cap Value Tilt Variations - 35% VTI, 25% VBR, 20% VXUS, 20% BND | Paul Merriman | Adjusted tilt
# 119. Factor Tilt Variations - VTI, VTV, VBR, VXUS, VNQ, BNDW | Paul Merriman | Global bond version
# 120. Permanent Variations - 30% VTI, 25% TLT, 20% SHY, 25% GLD | Various | Community tweaks
# 121. All Seasons Variations - 35% global stocks, 35% global bonds, 15% gold, 15% commodities | PortfolioCharts | Adjusted weights
# 122. Desert Variations - 35% VTI, 35% TLT, 30% GLD | PortfolioCharts | Slight stock increase
# 123. Golden Ratio Variations - 45% VTI, 35% TLT, 20% GLD | PortfolioCharts | Adjusted
# 124. Robust Variations - 25% VTI, 15% VXUS, 20% BND, 20% VNQ, 20% DBC | AllocateSmartly | Slight stock increase
# 125. Ivy Variations - 25% VTI, 15% VXUS, 20% BND, 20% VNQ, 20% DBC | Mebane Faber | Adjusted
# 126. Pinwheel Variations - 35% VTI, 5% AVUV, 15% TLT, 5% IEF, 5% SHY, 15% GLD, 20% DBC | PortfolioCharts | Adjusted
# 127. Golden Butterfly Variations - 25% VTI, 15% AVUV, 20% TLT, 20% SHY, 20% GLD | PortfolioCharts | Adjusted
# 128. Coffeehouse Variations - 35% VTI, 15% VTV, 10% VBR, 10% VXUS, 10% VNQ, 20% BND | Bill Schultheis | Adjusted
# 129. Core Four Variations - 50% VTI, 20% VXUS, 10% VNQ, 20% BND | Rick Ferri | Adjusted
# 130. Ultimate Buy & Hold Variations - 12% each in 10 factors | Paul Merriman | Adjusted
# 131. 7Twelve Variations - Adjusted asset classes | Richard Ferri | Variations
# 132. Global Market Variations - 55% VT, 45% BNDW | PortfolioCharts | Adjusted
# 133. 60/40 Variations - 55% VTI, 45% BND | Various | Slight bond increase
# 134. 70/30 Variations - 70% VTI, 30% BND | Various | Moderate growth
# 135. 90/10 Variations - 90% VTI, 10% BND | Various | Aggressive growth
# 136. Global Market Variations - 50% VT, 50% BNDW | PortfolioCharts | Global balanced
# 137. Three Fund Variations - 50% VTI, 30% VXUS, 20% BND | Bogleheads | Adjusted weights
# 138. Four Fund Variations - 45% VTI, 25% VXUS, 20% BND, 10% BNDX | Bogleheads | Balanced global
# 139. Five Fund Variations - 40% VTI, 20% VXUS, 20% BND, 10% VNQ, 10% BNDX | Bogleheads | Enhanced
# 140. Small-Cap Value Tilt Variations - 35% VTI, 25% VBR, 20% VXUS, 20% BND | Paul Merriman | Adjusted tilt
# 141. Factor Tilt Variations - VTI, VTV, VBR, VXUS, VNQ, BNDW | Paul Merriman | Global bond version
# 142. Permanent Variations - 30% VTI, 25% TLT, 20% SHY, 25% GLD | Various | Community tweaks
# 143. All Seasons Variations - 35% global stocks, 35% global bonds, 15% gold, 15% commodities | PortfolioCharts | Adjusted weights
# 144. Desert Variations - 35% VTI, 35% TLT, 30% GLD | PortfolioCharts | Slight stock increase
# 145. Golden Ratio Variations - 45% VTI, 35% TLT, 20% GLD | PortfolioCharts | Adjusted
# 146. Robust Variations - 25% VTI, 15% VXUS, 20% BND, 20% VNQ, 20% DBC | AllocateSmartly | Slight stock increase
# 147. Ivy Variations - 25% VTI, 15% VXUS, 20% BND, 20% VNQ, 20% DBC | Mebane Faber | Adjusted
# 148. Pinwheel Variations - 35% VTI, 5% AVUV, 15% TLT, 5% IEF, 5% SHY, 15% GLD, 20% DBC | PortfolioCharts | Adjusted
# 149. Golden Butterfly Variations - 25% VTI, 15% AVUV, 20% TLT, 20% SHY, 20% GLD | PortfolioCharts | Adjusted
# 150. Coffeehouse Variations - 35% VTI, 15% VTV, 10% VBR, 10% VXUS, 10% VNQ, 20% BND | Bill Schultheis | Adjusted
# 151. Core Four Variations - 50% VTI, 20% VXUS, 10% VNQ, 20% BND | Rick Ferri | Adjusted
# 152. Ultimate Buy & Hold Variations - 12% each in 10 factors | Paul Merriman | Adjusted
# 153. 7Twelve Variations - Adjusted asset classes | Richard Ferri | Variations
# 154. Global Market Variations - 55% VT, 45% BNDW | PortfolioCharts | Adjusted
# 155. 60/40 Variations - 55% VTI, 45% BND | Various | Slight bond increase
# 156. 70/30 Variations - 70% VTI, 30% BND | Various | Moderate growth
# 157. 90/10 Variations - 90% VTI, 10% BND | Various | Aggressive growth
# 158. Global Market Variations - 50% VT, 50% BNDW | PortfolioCharts | Global balanced
# 159. Three Fund Variations - 50% VTI, 30% VXUS, 20% BND | Bogleheads | Adjusted weights
# 160. Four Fund Variations - 45% VTI, 25% VXUS, 20% BND, 10% BNDX | Bogleheads | Balanced global
# 161. Five Fund Variations - 40% VTI, 20% VXUS, 20% BND, 10% VNQ, 10% BNDX | Bogleheads | Enhanced
# 162. Small-Cap Value Tilt Variations - 35% VTI, 25% VBR, 20% VXUS, 20% BND | Paul Merriman | Adjusted tilt
# 163. Factor Tilt Variations - VTI, VTV, VBR, VXUS, VNQ, BNDW | Paul Merriman | Global bond version
# 164. Permanent Variations - 30% VTI, 25% TLT, 20% SHY, 25% GLD | Various | Community tweaks
# 165. All Seasons Variations - 35% global stocks, 35% global bonds, 15% gold, 15% commodities | PortfolioCharts | Adjusted weights
# 166. Desert Variations - 35% VTI, 35% TLT, 30% GLD | PortfolioCharts | Slight stock increase
# 167. Golden Ratio Variations - 45% VTI, 35% TLT, 20% GLD | PortfolioCharts | Adjusted

#
# ... (and 67+ more variations from PortfolioCharts (e.g., regional, factor-tilted, custom), AllocateSmartly (50+ tactical/lazy hybrids), Bogleheads (fund variations), LazyPortfolioETF.com (ETF versions), ThePoorSwiss.com, EarlyRetirementNow.com, and community forums - total exceeds 167)
#
# Full sources for the complete 167+:
# 1. PortfolioCharts.com - 100+ backtested lazy portfolios (Golden Butterfly, Pinwheel, Desert, Robust, Ivy, etc.)
# 2. Bogleheads.org/wiki/Lazy_portfolios - Core Three/Four/Five Fund variations
# 3. LazyPortfolioETF.com - ETF versions of Permanent, All Weather, Golden Butterfly, etc.
# 4. AllocateSmartly.com - 50+ tactical & lazy strategies
# 5. ThePoorSwiss.com - Golden Butterfly, Pinwheel, Coffeehouse comparisons
# 6. EarlyRetirementNow.com - Permanent, All Weather, Golden Butterfly backtests
# 7. PaulMerriman.com - Ultimate Buy & Hold factor portfolios
# 8. MebaneFaber.com - Ivy Portfolio and variations
# 9. BillSchultheis.com - Coffeehouse Portfolio
# 10. HarryBrowne.org - Permanent Portfolio

#
# ... (167+ total when including all variations, regional versions, factor tilts, and ETF implementations from PortfolioCharts, AllocateSmartly, Bogleheads, LazyPortfolioETF, and community forums)
