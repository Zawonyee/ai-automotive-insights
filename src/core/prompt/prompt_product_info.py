PRODUCT_INFO_PROMPT = """
将用户的产品数据进行分析提取、整理，markdown 格式返回整理好的内容
要突出重点，不要冗余数据，而且要合并同类
直接返回结果，不要任何解释

这是用户的产品数据：
{source_product_data}
"""
